"""The eb command: eb -s PACKAGE, eb --list-repos."""

import argparse
import os
import re
import sys
from dataclasses import dataclass

from eb import __version__, api, local

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_AMBIGUOUS = 2

# Checked before the tree is asked: Portage raises on a malformed atom rather
# than answering that there is no such package.
ATOM = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9+_.-]*/[A-Za-z0-9_][A-Za-z0-9+_-]*$")
NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9+_-]*$")

# (title, minimum width); a longer value widens its column.
COLUMNS = (("VERSION", 12), ("SLOT", 7), ("STATUS", 13), ("REPOSITORY", 13), ("INFO", 0))

STATUS_COLORS = {"stable": "green", "testing": "yellow", "live": "dim", "unsupported": "dim"}

NOT_SYNCED = "not synced"
NOT_CONFIGURED = "not configured"
NO_LONGER_IN_TREE = "installed (no longer in tree)"


class Style:
    """ANSI colours, only for a terminal and only without NO_COLOR."""

    CODES = {"bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33", "cyan": "36"}

    def __init__(self, stream):
        self.enabled = stream.isatty() and not os.environ.get("NO_COLOR")

    def __call__(self, text, color):
        if not (self.enabled and color and text):
            return text
        return f"\033[{self.CODES[color]}m{text}\033[0m"


def error(message):
    print(f"{Style(sys.stderr)('error:', 'red')} {message}", file=sys.stderr)


def warning(message):
    print(f"{Style(sys.stderr)('warning:', 'yellow')} {message}", file=sys.stderr)


@dataclass
class Row:
    ebuild: local.Ebuild
    status: str
    source: str  # "tree", "gone" (installed, no ebuild left) or "remote"
    info: str = ""

    @property
    def live(self):
        return self.status == "live"


class Remote:
    """ebuilds.info, degraded to silence after its first failure.

    One warning is printed, and every later call answers None, so the rest of
    the run carries on with the local tree alone."""

    def __init__(self):
        self.client = None
        self.failed = False

    def call(self, method, *args):
        if self.failed:
            return None
        try:
            if self.client is None:
                self.client = api.Client()
            return getattr(self.client, method)(*args)
        except api.ApiError:
            self.failed = True
            warning("ebuilds.info unavailable, showing local Portage tree only")
            return None

    def close(self):
        if self.client is not None:
            self.client.close()


class Parser(argparse.ArgumentParser):
    # argparse exits with 2 on bad usage, and eb keeps 2 for an ambiguous name.
    def error(self, message):
        self.print_usage(sys.stderr)
        error(message)
        raise SystemExit(EXIT_ERROR)


def parse_args(argv):
    options = {}
    if sys.version_info >= (3, 14):
        # argparse colours help and usage by itself since 3.14, even into a
        # pipe when FORCE_COLOR is set; hold it to the rule the rest follows.
        options["color"] = Style(sys.stdout).enabled and Style(sys.stderr).enabled
    parser = Parser(
        prog="eb",
        description="Show which versions of a Gentoo package are available, installed and current.",
        **options,
    )
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument(
        "-s", "--search", metavar="PACKAGE", help="package to look up: a name or category/name"
    )
    action.add_argument(
        "--list-repos", action="store_true", help="list the repositories Portage has configured"
    )
    parser.add_argument(
        "--arch", help="architecture to judge KEYWORDS for (default: ARCH from Portage)"
    )
    parser.add_argument(
        "--all-repos",
        action="store_true",
        help="also look at overlays known to ebuilds.info that are not configured here",
    )
    parser.add_argument(
        "--offline", action="store_true", help="use the local Portage tree only, no network"
    )
    parser.add_argument("-V", "--version", action="version", version=f"eb {__version__}")

    args = parser.parse_args(argv)
    if args.offline and args.all_repos:
        parser.error("--all-repos needs ebuilds.info and cannot be combined with --offline")
    return args


def main(argv=None):
    args = parse_args(argv)
    if local.portage is None:
        error("python module 'portage' not available (are you on Gentoo?)")
        return EXIT_ERROR
    try:
        if args.list_repos:
            return list_repos()
        return search(args)
    except KeyboardInterrupt:
        return EXIT_ERROR


def list_repos():
    repos = local.repositories()
    width = max(len(name) for name, _ in [("NAME", ""), *repos]) + 3
    print("NAME".ljust(width) + "PATH")
    for name, path in repos:
        print(name.ljust(width) + path)
    return EXIT_OK


def search(args):
    query = args.search
    if not (ATOM.match(query) or NAME.match(query)):
        error(f"'{query}' is not a package name or category/name")
        return EXIT_ERROR

    arch = args.arch or local.detect_arch()
    if args.arch:
        known = local.known_arches()
        if known and arch not in known:
            error(f"unknown architecture '{arch}'")
            return EXIT_ERROR

    remote = None if args.offline else Remote()
    try:
        return report(query, arch, args.all_repos, remote)
    finally:
        if remote is not None:
            remote.close()


def report(query, arch, all_repos, remote):
    matches = local.resolve(query)
    if not matches and remote is not None:
        if "/" in query:
            # Possibly added to its repository after the last sync; the rows
            # gathered below decide whether it exists at all.
            matches = [query]
        elif all_repos:
            matches = remote.call("find", query) or []

    if not matches:
        error(f"package '{query}' was not found")
        return EXIT_ERROR
    if len(matches) > 1:
        ambiguous(matches)
        return EXIT_AMBIGUOUS

    cp = matches[0]
    installed = sorted(local.installed(cp), key=lambda e: local.version_key(e.version), reverse=True)
    rows = gather(cp, arch, installed, all_repos, remote)

    if not rows:
        if remote is not None and remote.failed:
            error(f"ebuilds.info unavailable and local Portage tree has no ebuilds for {cp}")
        else:
            error(f"package '{query}' was not found")
        return EXIT_ERROR

    render(cp, arch, installed, rows)
    return EXIT_OK


def ambiguous(matches):
    lines = ["Multiple packages found:", ""]
    lines += [f"  {cp}" for cp in matches]
    lines += ["", "Use the full package atom, for example:", "", f"  eb -s {matches[0]}"]
    print("\n".join(lines), file=sys.stderr)


def gather(cp, arch, installed, all_repos, remote):
    """Every row of the table: the local tree, installed versions it no longer
    carries, and what ebuilds.info adds. Sorted live first, then newest first."""
    tree = local.available(cp)
    in_tree = {(e.version, e.repo) for e in tree}
    installed_keys = {(e.version, e.repo) for e in installed}

    rows = [
        Row(e, local.keyword_status(e, arch), "tree", "installed" if (e.version, e.repo) in installed_keys else "")
        for e in tree
    ]
    rows += [
        Row(e, local.keyword_status(e, arch), "gone", NO_LONGER_IN_TREE)
        for e in installed
        if (e.version, e.repo) not in in_tree
    ]

    if remote is not None:
        configured = {name for name, _ in local.repositories()}
        for overlay, ebuilds in remote_ebuilds(cp, all_repos, remote):
            rows += remote_rows(overlay, ebuilds, tree, in_tree, configured, arch)

    # Stable sorts, least significant key first.
    rows.sort(key=lambda r: r.ebuild.repo.lower())
    rows.sort(key=lambda r: r.source == "remote")
    rows.sort(key=lambda r: local.version_key(r.ebuild.version), reverse=True)
    rows.sort(key=lambda r: not r.live)
    return rows


def remote_ebuilds(cp, all_repos, remote):
    """(overlay, ebuilds) from ebuilds.info: ::gentoo alone, or with --all-repos
    every overlay the index knows to carry CP."""
    if not all_repos:
        found = remote.call("package", cp, "gentoo")
        return [("gentoo", found[1])] if found else []

    first = remote.call("package", cp)
    if not first:
        return []
    overlay, ebuilds, others = first
    pairs = [(overlay, ebuilds)]
    for other in others:
        found = remote.call("package", cp, other)
        if found:
            pairs.append((other, found[1]))
    return pairs


def remote_rows(overlay, ebuilds, tree, in_tree, configured, arch):
    if overlay not in configured:
        return [
            Row(e, local.keyword_status(e, arch), "remote", NOT_CONFIGURED)
            for e in ebuilds
            if (e.version, overlay) not in in_tree
        ]

    # An ebuild the index lists but the local copy lacks is normally one added
    # after the last sync. One older than everything the local copy still has is
    # the opposite: dropped locally already, with the index not caught up yet.
    local_versions = [e.version for e in tree if e.repo == overlay and not local.is_live(e)]
    oldest = min(local_versions, key=local.version_key) if local_versions else None

    return [
        Row(e, local.keyword_status(e, arch), "remote", NOT_SYNCED)
        for e in ebuilds
        if (e.version, overlay) not in in_tree
        and not (oldest and not local.is_live(e) and local.vercmp(e.version, oldest) < 0)
    ]


def newest(versions):
    return max(versions, key=local.version_key, default=None)


def newer(a, b):
    return a is not None and local.vercmp(a, b) > 0


def render(cp, arch, installed, rows):
    style = Style(sys.stdout)
    out = ["", style(cp, "bold"), f"Architecture: {arch}", ""]

    if installed:
        versions = ", ".join(f"{style(e.version, 'cyan')} ({e.repo})" for e in installed)
        out.append(f"Installed: {versions}")
    else:
        out.append("Installed: not installed")
    out.append("")

    out += table(rows, style)
    out.append("")

    candidates = [r for r in rows if r.source == "tree" and not r.live]
    stable = newest(r.ebuild.version for r in candidates if r.status == "stable")
    testing = newest(r.ebuild.version for r in candidates if r.status == "testing")
    out.append(f"Latest stable:  {stable or 'none'}")
    out.append(f"Latest testing: {testing or 'none'}")

    upstream = [r for r in rows if r.source == "remote" and not r.live]
    if upstream:
        best = max(upstream, key=lambda r: local.version_key(r.ebuild.version))
        if not candidates or newer(best.ebuild.version, newest(r.ebuild.version for r in candidates)):
            out.append(f"Newer upstream: {best.ebuild.version} ({best.ebuild.repo}, {best.info})")
    out.append("")

    out += summary(installed, rows, style)
    print("\n".join(out))


def table(rows, style):
    cells = [(r.ebuild.version, r.ebuild.slot, r.status, r.ebuild.repo, r.info) for r in rows]
    widths = [
        max([minimum, len(title) + 2] + [len(c[i]) + 2 for c in cells])
        for i, (title, minimum) in enumerate(COLUMNS)
    ]

    def line(values, colors):
        parts = [
            style(value, color) + " " * (width - len(value))
            for value, color, width in zip(values, colors, widths)
        ]
        return "".join(parts).rstrip()

    lines = [line([title for title, _ in COLUMNS], [None] * len(COLUMNS))]
    for row, values in zip(rows, cells):
        info_color = "cyan" if row.info.startswith("installed") else None
        lines.append(line(values, [None, None, STATUS_COLORS.get(row.status), None, info_color]))
    return lines


def summary(installed, rows, style):
    if not installed:
        return ["Status: not installed"]

    def paint(label, value):
        if label != "Status":
            return value
        if value.startswith("up to date"):
            return style(value, "green")
        if value.startswith("update available"):
            return style(value, "yellow")
        return value

    if len(installed) == 1:
        return [f"{label}: {paint(label, value)}" for label, value in assess(installed[0], rows)]

    # Several slots: each is judged against the ebuilds of its own slot.
    out = []
    for ebuild in installed:
        out.append(f"Slot {ebuild.slot}:")
        out += [f"  {label}: {paint(label, value)}" for label, value in assess(ebuild, rows)]
    return out


def assess(ebuild, rows):
    """(label, value) summary lines for one installed version."""
    own = next(
        r for r in rows
        if r.source in ("tree", "gone") and (r.ebuild.version, r.ebuild.repo) == (ebuild.version, ebuild.repo)
    )
    slot = [r for r in rows if r.source == "tree" and not r.live and r.ebuild.slot == ebuild.slot]
    latest_stable = newest(r.ebuild.version for r in slot if r.status == "stable")
    # A newer stable is as much an update for someone on testing as a newer
    # testing version is.
    latest_any = newest(r.ebuild.version for r in slot if r.status in ("stable", "testing"))

    if own.live:
        return [("Channel", "live"), ("Status", "live ebuild installed")]

    if own.source == "gone":
        lines = [("Status", "installed version no longer in tree")]
        if newer(latest_stable, ebuild.version):
            lines.append(("Update", f"{ebuild.version} -> {latest_stable}"))
        return lines

    if own.status == "testing":
        if newer(latest_any, ebuild.version):
            return [
                ("Channel", "testing"),
                ("Status", "update available (testing)"),
                ("Update", f"{ebuild.version} -> {latest_any}"),
            ]
        return [("Channel", "testing"), ("Status", "up to date (testing)")]

    if own.status == "stable":
        if newer(latest_stable, ebuild.version):
            return [("Status", "update available"), ("Update", f"{ebuild.version} -> {latest_stable}")]
        return [("Status", "up to date")]

    # Installed although its ebuild carries no keyword for this architecture,
    # e.g. accepted with ** in package.accept_keywords.
    lines = [("Channel", "unsupported")]
    if newer(latest_any, ebuild.version):
        return lines + [("Status", "update available"), ("Update", f"{ebuild.version} -> {latest_any}")]
    return lines + [("Status", "up to date")]
