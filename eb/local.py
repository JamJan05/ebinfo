"""The local Portage installation: the configured repositories, the ebuilds they
carry and what is installed from them. Nothing in here touches the network."""

import functools
import os
import re
from dataclasses import dataclass

try:
    import portage
    from portage.dep import Atom, use_reduce
    from portage.exception import InvalidDependString
    from portage.package.ebuild.getmaskingreason import getmaskingreason
    from portage.package.ebuild.getmaskingstatus import _getmaskingstatus
    from portage.versions import cpv_getversion
    from portage.versions import vercmp as portage_vercmp
except ImportError:  # not a Gentoo system; cli.main reports it
    portage = None

# 9999, 99999999, 3.0.9999: the version numbers Gentoo gives live ebuilds.
LIVE_VERSION = re.compile(r"(?:^|\.)9{4,}(?:-r\d+)?$")


@dataclass(frozen=True)
class Ebuild:
    version: str  # with the revision, e.g. 2.96.0-r1
    slot: str  # without the sub-slot
    keywords: str
    repo: str
    properties: str = ""


@dataclass(frozen=True)
class UseFlag:
    name: str  # the whole flag, e.g. python_targets_python3_14
    enabled: bool
    fixed: bool = False  # forced on or masked off by the profile: not the user's choice
    installed: bool | None = None  # its state in the installed build of this slot; None without one
    description: str = ""
    group: str = ""  # the USE_EXPAND variable, e.g. PYTHON_TARGETS; "" for a plain flag

    @property
    def value(self):
        """The flag without its USE_EXPAND prefix: python3_14 of python_targets_python3_14."""
        return self.name[len(self.group) + 1:] if self.group else self.name


@dataclass(frozen=True)
class UseReport:
    ebuild: Ebuild
    installed_only: bool  # no ebuild left in the tree: the flags are those of the installed build
    flags: tuple


DEP_KINDS = (("B", "BDEPEND"), ("D", "DEPEND"), ("R", "RDEPEND"), ("P", "PDEPEND"), ("I", "IDEPEND"))


@dataclass(frozen=True)
class Dependency:
    atom: str  # with USE conditionals resolved, e.g. dev-lang/python-exec[python_targets_python3_14]
    kinds: str  # letters of DEP_KINDS, in that order: "DR" for DEPEND and RDEPEND
    matching: tuple  # installed versions that satisfy the atom
    present: tuple  # installed versions of the package, satisfying or not
    blocker: bool = False
    choice: int | None = None  # the members of one || group share a number

    @property
    def satisfied(self):
        return bool(self.matching) != self.blocker


@dataclass(frozen=True)
class DepReport:
    ebuild: Ebuild
    installed_only: bool
    deps: tuple


@dataclass(frozen=True)
class Visibility:
    """Whether Portage would consider one ebuild at all, and why not."""

    ebuild: Ebuild
    visible: bool
    reasons: tuple  # (kind, text, where): kind is keyword, mask, license, eapi or other
    accepted: tuple  # keywords package.accept_keywords grants it, e.g. ("~amd64",)
    unmasked: bool = False  # in package.mask, but let through by package.unmask


@dataclass(frozen=True)
class License:
    """One ebuild's LICENSE under the USE flags in effect for it."""

    ebuild: Ebuild
    text: str  # reduced: no USE conditionals left, || groups as (A | B)
    missing: tuple  # licences neither ACCEPT_LICENSE nor package.license accepts
    by_user: tuple  # licences package.license accepts for this version


@dataclass(frozen=True)
class LicenseReport:
    accept_license: str
    rows: tuple
    licenses: tuple  # (name, groups, path) for every distinct licence named above


@dataclass(frozen=True)
class MaskReport:
    arch: str
    accept_keywords: str
    rows: tuple


@dataclass
class Target:
    """The ebuild -u and -d describe, with the USE flags in effect for it."""

    cpv: str
    db: object  # porttree (an ebuild) or vartree (an installed build with no ebuild left)
    ebuild: Ebuild
    use: set  # flags enabled
    fixed: set  # flags forced on or masked off by the profile
    installed_only: bool

    def aux(self, *keys):
        return self.db.aux_get(self.cpv, list(keys), myrepo=self.ebuild.repo)


def main_slot(slot):
    """SLOT without its sub-slot: 0/3 is slot 0 as far as upgrades go."""
    return slot.split("/", 1)[0] or "0"


def _porttree():
    return portage.db[portage.root]["porttree"].dbapi


def _vartree():
    return portage.db[portage.root]["vartree"].dbapi


def detect_arch():
    return portage.settings["ARCH"]


def known_arches():
    """Architecture names from ::gentoo's profiles/arch.list; empty if unreadable."""
    path = _porttree().getRepositoryPath("gentoo")
    if not path:
        return set()
    try:
        with open(f"{path}/profiles/arch.list", encoding="utf-8") as fh:
            return {line.split("#", 1)[0].strip() for line in fh} - {""}
    except OSError:
        return set()


def repositories():
    """(name, path) of every repository Portage has configured, in its order."""
    return [(repo.name, repo.location) for repo in _porttree().repositories]


def resolve(query):
    """Atoms matching QUERY, a bare name or category/name.

    Installed packages count as well as the tree: a package dropped from every
    repository is still worth reporting as installed but no longer in tree."""
    port, var = _porttree(), _vartree()
    if "/" in query:
        return [query] if port.cp_list(query) or var.cp_list(query) else []
    # One cp_list() per category is far cheaper than cp_all(), which lists
    # every package directory of every repository.
    found = {f"{category}/{query}" for category in port.categories if port.cp_list(f"{category}/{query}")}
    found |= {cp for cp in var.cp_all() if cp.partition("/")[2] == query}
    return sorted(found)


def available(cp):
    """Every ebuild of CP in every configured repository.

    cp_list() rather than match(): match() only answers with what the current
    ACCEPT_KEYWORDS and masks let through. A version carried by two repositories
    comes back once per repository, each entry naming its own."""
    port = _porttree()
    found = []
    for cpv in port.cp_list(cp):
        try:
            keywords, slot, properties = port.aux_get(
                cpv, ["KEYWORDS", "SLOT", "PROPERTIES"], myrepo=cpv.repo
            )
        except KeyError:
            # Metadata that cannot be generated (a syntax error, an unknown
            # EAPI) means Portage could not install this ebuild either.
            continue
        found.append(Ebuild(cpv_getversion(cpv), main_slot(slot), keywords, cpv.repo, properties))
    return found


def installed(cp):
    """The installed versions of CP, one per slot, as recorded at merge time."""
    var = _vartree()
    found = []
    for cpv in var.match(cp):
        repo, keywords, slot, properties = var.aux_get(
            cpv, ["repository", "KEYWORDS", "SLOT", "PROPERTIES"]
        )
        found.append(
            Ebuild(cpv_getversion(cpv), main_slot(slot), keywords, repo or "unknown", properties)
        )
    return found


def vercmp(a, b):
    """Gentoo's version order, as a cmp function."""
    return portage_vercmp(a, b) or 0


version_key = functools.cmp_to_key(vercmp)


def is_live(ebuild):
    return "live" in ebuild.properties.split() or bool(LIVE_VERSION.search(ebuild.version))


def keyword_status(ebuild, arch):
    """live, stable, testing or unsupported, judged for ARCH alone.

    The user's ACCEPT_KEYWORDS plays no part: this describes the ebuild, not
    whether this system would accept it."""
    if is_live(ebuild):
        return "live"
    keywords = ebuild.keywords.split()
    if arch in keywords:
        return "stable"
    if f"~{arch}" in keywords:
        return "testing"
    return "unsupported"


def target(cp):
    """The ebuild Portage would install for CP now (emerge's choice, or the
    newest when none is visible) with its USE flags under the current profile,
    make.conf and package.use. Without any ebuild left in the tree, the newest
    installed build with the flags recorded at merge time. None when CP is
    neither in the tree nor installed."""
    port, var = _porttree(), _vartree()
    cpv = port.xmatch("bestmatch-visible", cp) or (port.cp_list(cp) or [None])[-1]
    if cpv:
        keywords, slot, properties = port.aux_get(cpv, ["KEYWORDS", "SLOT", "PROPERTIES"], myrepo=cpv.repo)
        settings = portage.config(clone=portage.settings)
        settings.setcpv(cpv, mydb=port)
        ebuild = Ebuild(cpv_getversion(cpv), main_slot(slot), keywords, cpv.repo, properties)
        use = set(settings["PORTAGE_USE"].split())
        return Target(cpv, port, ebuild, use, set(settings.useforce) | set(settings.usemask), False)

    merged = var.match(cp)
    if not merged:
        return None
    cpv = merged[-1]
    repo, keywords, slot, properties, use = var.aux_get(
        cpv, ["repository", "KEYWORDS", "SLOT", "PROPERTIES", "USE"]
    )
    ebuild = Ebuild(cpv_getversion(cpv), main_slot(slot), keywords, repo or "unknown", properties)
    return Target(cpv, var, ebuild, set(use.split()), set(), True)


def use_flags(cp):
    """The USE flags of target(cp), or None without one."""
    chosen = target(cp)
    if chosen is None:
        return None
    (iuse,) = chosen.aux("IUSE")
    directory = "" if chosen.installed_only else os.path.dirname(chosen.db.findname(chosen.cpv, myrepo=chosen.ebuild.repo) or "")

    # IUSE marks defaults with + and -; the effective state comes from Portage.
    names = sorted({flag.lstrip("+-") for flag in iuse.split()})
    groups = use_expand()
    hidden = set(portage.settings.get("USE_EXPAND_HIDDEN", "").split())
    previous = None if chosen.installed_only else installed_use(cp, chosen.ebuild.slot)
    describe = describer(directory)

    flags = []
    for name in names:
        group = expand_group(name, groups)
        if group in hidden:  # KERNEL, ELIBC, ...: fixed by the profile and noise to a reader
            continue
        flags.append(
            UseFlag(
                name,
                name in chosen.use,
                name in chosen.fixed,
                None if previous is None else name in previous,
                describe(name, group),
                group,
            )
        )
    return UseReport(chosen.ebuild, chosen.installed_only, tuple(flags))


def dependencies(cp):
    """The dependencies of target(cp) under its USE flags, each with what is
    installed for it. None without a target; the report's deps are None when
    Portage cannot parse a dependency string."""
    chosen = target(cp)
    if chosen is None:
        return None
    eapi, *strings = chosen.aux("EAPI", *[name for _, name in DEP_KINDS])
    try:
        reduced = [
            use_reduce(text, uselist=chosen.use, eapi=eapi, opconvert=True, token_class=Atom)
            for text in strings
        ]
    except InvalidDependString:
        return DepReport(chosen.ebuild, chosen.installed_only, None)

    # (atom, choice) -> kinds; the choice numbers keep || groups together and
    # the dict keeps the order atoms were first seen in.
    kinds, choices = {}, [0]
    for (letter, _), tree in zip(DEP_KINDS, reduced):
        for atom, choice in flatten_deps(tree, choices):
            key = (atom.evaluate_conditionals(chosen.use), choice)
            kinds[key] = kinds.get(key, "") + letter

    var = _vartree()
    deps = []
    for (atom, choice), letters in kinds.items():
        plain = Atom(atom.lstrip("!"))
        matching = tuple(cpv_getversion(cpv) for cpv in var.match(plain))
        present = tuple(cpv_getversion(cpv) for cpv in var.match(plain.cp))
        deps.append(Dependency(str(atom), letters, matching, present, bool(atom.blocker), choice))
    return DepReport(chosen.ebuild, chosen.installed_only, tuple(deps))


def flatten_deps(tree, counter, choice=None):
    """(atom, choice) for every atom of a use_reduce() tree: choice is None for
    an ordinary dependency and one number for all members of a || group.
    COUNTER is a one-element list numbering the groups across calls."""
    if tree and tree[0] == "||":
        counter[0] += 1
        choice = counter[0]
        tree = tree[1:]
    for item in tree:
        if isinstance(item, list):
            yield from flatten_deps(item, counter, choice)
        else:
            yield item, choice


def installed_use(cp, slot):
    """The USE flags the installed build of CP in SLOT was made with, or None."""
    var = _vartree()
    for cpv in var.match(cp):
        use, iuse, merged_slot = var.aux_get(cpv, ["USE", "IUSE", "SLOT"])
        if main_slot(merged_slot) == slot:
            return set(use.split()) & {flag.lstrip("+-") for flag in iuse.split()}
    return None


def use_expand():
    return portage.settings.get("USE_EXPAND", "").split()


def expand_group(name, groups):
    """The USE_EXPAND variable NAME belongs to, longest prefix first, or ""."""
    matching = [g for g in groups if name.startswith(g.lower() + "_")]
    return max(matching, key=len, default="")


def describer(directory):
    """A function giving a flag's description: from the package's metadata.xml,
    else from profiles/desc/GROUP.desc or profiles/use.desc of any repository."""
    local = package_descriptions(directory) if directory else {}
    repos = [path for _, path in repositories()]
    cache = {}

    def profile(relpath):
        if relpath not in cache:
            found = {}
            for path in repos:
                for key, text in read_desc(f"{path}/profiles/{relpath}").items():
                    found.setdefault(key, text)
            cache[relpath] = found
        return cache[relpath]

    def describe(name, group):
        if name in local:
            return local[name]
        if group:
            return profile(f"desc/{group.lower()}.desc").get(name[len(group) + 1:], "")
        return profile("use.desc").get(name, "")

    return describe


def package_descriptions(directory):
    """flag -> description from DIRECTORY/metadata.xml; empty when unreadable."""
    try:
        from portage.xml.metadata import MetaDataXML

        entries = MetaDataXML(os.path.join(directory, "metadata.xml"), None).use()
    except Exception:  # missing, malformed, or an old Portage without the module
        return {}
    found = {}
    for entry in entries:
        text = " ".join((entry.description or "").split())
        # An unrestricted description is the general one; a restricted one
        # applies to some versions only and serves when there is nothing else.
        if not entry.restrict:
            found[entry.name] = text
        else:
            found.setdefault(entry.name, text)
    return found


def read_desc(path):
    """key -> description from a Gentoo 'key - description' file; empty when unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            return parse_desc(fh)
    except OSError:
        return {}


def parse_desc(lines):
    found = {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, text = line.partition(" - ")
        if sep:
            found[key.strip()] = text.strip()
    return found


def visibility(cp):
    """Every ebuild of CP in the tree with Portage's verdict on it under the
    current profile, ACCEPT_KEYWORDS, package.accept_keywords, package.mask,
    package.unmask and ACCEPT_LICENSE. None without any ebuild."""
    port, settings = _porttree(), portage.settings
    accept = settings["ACCEPT_KEYWORDS"]
    rows = []
    for cpv in port.cp_list(cp):
        try:
            keywords, slot, properties = port.aux_get(cpv, ["KEYWORDS", "SLOT", "PROPERTIES"], myrepo=cpv.repo)
        except KeyError:
            continue
        ebuild = Ebuild(cpv_getversion(cpv), main_slot(slot), keywords, cpv.repo, properties)
        reasons = []
        for reason in _getmaskingstatus(cpv, settings, port, myrepo=cpv.repo):
            if reason.category == "KEYWORDS":
                reasons.append(("keyword", reason.message, ""))
            elif reason.category in ("package.mask", "profile"):
                comment, where = getmaskingreason(
                    cpv, settings=settings, portdb=port, return_location=True, myrepo=cpv.repo
                )
                reasons.append(("mask", (comment or "").strip(), short_location(where or "")))
            elif reason.category == "LICENSE":
                reasons.append(("license", reason.message.replace(" license(s)", ""), ""))
            elif reason.category == "EAPI":
                reasons.append(("eapi", reason.message.replace("EAPI ", ""), ""))
            else:
                reasons.append(("other", f"{reason.category}: {reason.message}", ""))
        accepted = tuple(settings._keywords_manager.getPKeywords(cpv, slot, cpv.repo, accept))
        raw_mask = settings._mask_manager.getRawMaskAtom(cpv, slot, cpv.repo)
        unmasked = bool(raw_mask) and not any(kind == "mask" for kind, _, _ in reasons)
        rows.append(Visibility(ebuild, not reasons, tuple(reasons), accepted, unmasked))
    if not rows:
        return None
    return MaskReport(settings["ARCH"], accept, tuple(rows))


def short_location(path):
    """A mask file named by its repository rather than its full path:
    gentoo::profiles/package.mask; /etc/portage paths stay as they are."""
    for name, location in repositories():
        if location and path.startswith(location.rstrip("/") + "/"):
            return f"{name}::{path[len(location.rstrip('/')) + 1:]}"
    return path


def licenses(cp):
    """Every ebuild of CP in the tree with its LICENSE and whether this system
    accepts it, plus the groups and text file of each licence. None without
    any ebuild."""
    port = _porttree()
    accept = portage.settings["ACCEPT_LICENSE"]  # setcpv() below narrows it to the package
    settings = portage.config(clone=portage.settings)
    manager = settings._license_manager
    accepted_globally = list(manager._accept_license)
    rows, names = [], []
    for cpv in port.cp_list(cp):
        try:
            keywords, slot, properties, text = port.aux_get(
                cpv, ["KEYWORDS", "SLOT", "PROPERTIES", "LICENSE"], myrepo=cpv.repo
            )
        except KeyError:
            continue
        ebuild = Ebuild(cpv_getversion(cpv), main_slot(slot), keywords, cpv.repo, properties)
        settings.setcpv(cpv, mydb=port)
        use = settings["PORTAGE_USE"]
        try:
            tree = use_reduce(text, uselist=use.split(), opconvert=True)
            flat = [name for name in use_reduce(text, uselist=use.split(), flat=True) if name != "||"]
            missing = tuple(manager.getMissingLicenses(cpv, use, text, slot, cpv.repo))
        except InvalidDependString:
            tree, flat, missing = [text], [], ()
        by_user = manager._getPkgAcceptLicense(cpv, slot, cpv.repo)[len(accepted_globally):]
        by_user = tuple(dict.fromkeys(name for name in by_user if name in flat))
        rows.append(License(ebuild, format_license(tree), missing, by_user))
        names += [(name, cpv.repo) for name in flat]
    if not rows:
        return None

    groups = manager._license_groups
    known = {}
    for name, repo in names:
        known.setdefault(name, (name, tuple(sorted(g for g, members in groups.items() if name in members)), license_file(name, repo)))
    return LicenseReport(accept, tuple(rows), tuple(known[name] for name in sorted(known)))


def format_license(tree):
    """A use_reduce() tree as text: items in order, each || group as (A | B),
    repeats dropped."""
    parts = []
    for item in tree:
        if isinstance(item, list):
            if item and item[0] == "||":
                text = "(" + " | ".join(format_license([x]) for x in item[1:]) + ")"
            else:
                text = format_license(item)
        else:
            text = item
        if text and text not in parts:
            parts.append(text)
    return " ".join(parts)


def license_file(name, repo):
    """The licence text: licenses/NAME in the ebuild's repository, else in any
    configured one (overlays lean on ::gentoo's), else ""."""
    port = _porttree()
    paths = [port.getRepositoryPath(repo)] + [path for _, path in repositories()]
    for path in paths:
        if path and os.path.isfile(f"{path}/licenses/{name}"):
            return f"{path}/licenses/{name}"
    return ""
