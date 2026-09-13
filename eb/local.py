"""The local Portage installation: the configured repositories, the ebuilds they
carry and what is installed from them. Nothing in here touches the network."""

import functools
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
