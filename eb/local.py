"""The local Portage installation: the configured repositories, the ebuilds they
carry and what is installed from them. Nothing in here touches the network."""

import functools
import os
import re
from dataclasses import dataclass

try:
    import portage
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


def use_flags(cp):
    """The USE flags of CP as Portage would build it now: of the ebuild emerge
    would pick, or of the newest one when none is visible, each judged under
    the current profile, make.conf and package.use. Without any ebuild left in
    the tree the flags recorded for the newest installed build are reported.
    None when CP is neither in the tree nor installed."""
    port, var = _porttree(), _vartree()
    cpv = port.xmatch("bestmatch-visible", cp) or (port.cp_list(cp) or [None])[-1]
    if cpv:
        keywords, slot, properties, iuse = port.aux_get(
            cpv, ["KEYWORDS", "SLOT", "PROPERTIES", "IUSE"], myrepo=cpv.repo
        )
        settings = portage.config(clone=portage.settings)
        settings.setcpv(cpv, mydb=port)
        enabled = set(settings["PORTAGE_USE"].split())
        fixed = set(settings.useforce) | set(settings.usemask)
        ebuild = Ebuild(cpv_getversion(cpv), main_slot(slot), keywords, cpv.repo, properties)
        directory = os.path.dirname(port.findname(cpv, myrepo=cpv.repo) or "")
        installed_only = False
    else:
        merged = var.match(cp)
        if not merged:
            return None
        cpv = merged[-1]
        repo, keywords, slot, properties, iuse, use = var.aux_get(
            cpv, ["repository", "KEYWORDS", "SLOT", "PROPERTIES", "IUSE", "USE"]
        )
        enabled, fixed = set(use.split()), set()
        ebuild = Ebuild(cpv_getversion(cpv), main_slot(slot), keywords, repo or "unknown", properties)
        directory = ""
        installed_only = True

    # IUSE marks defaults with + and -; the effective state comes from Portage.
    names = sorted({flag.lstrip("+-") for flag in iuse.split()})
    groups = use_expand()
    hidden = set(portage.settings.get("USE_EXPAND_HIDDEN", "").split())
    previous = None if installed_only else installed_use(cp, ebuild.slot)
    describe = describer(directory)

    flags = []
    for name in names:
        group = expand_group(name, groups)
        if group in hidden:  # KERNEL, ELIBC, ...: fixed by the profile and noise to a reader
            continue
        flags.append(
            UseFlag(
                name,
                name in enabled,
                name in fixed,
                None if previous is None else name in previous,
                describe(name, group),
                group,
            )
        )
    return UseReport(ebuild, installed_only, tuple(flags))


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
