"""The eb command: eb PACKAGE, eb --list-repos."""

import argparse
import os
import re
import shutil
import sys
import textwrap
from dataclasses import dataclass

from eb import __version__, api, local, messages
from eb.messages import t

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_AMBIGUOUS = 2
EXIT_INTERRUPTED = 130  # the shell convention for Ctrl+C

# Checked before the tree is asked: Portage raises on a malformed atom rather
# than answering that there is no such package.
ATOM = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9+_.-]*/[A-Za-z0-9_][A-Za-z0-9+_-]*$")
NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9+_-]*$")

COLUMNS = ("VERSION", "SLOT", "STATUS", "REPOSITORY", "INFO")
GAP = 2  # spaces between columns
MARK = "* "  # gutter in front of an installed row; other rows get blanks
LABELS = ("Installed", "Newer upstream", "Latest stable", "Latest testing", "Status", "Update", "USE flags", "Dependencies", "Masks", "Licenses")

STATUS_COLORS = {"stable": "green", "testing": "yellow", "live": "magenta", "unsupported": "dim"}
USE_COLORS = {True: "red", False: "blue"}  # enabled, disabled: the colours emerge uses
USE_INDENT = "  "
USE_SIGNS = {(True, False): "+", (False, False): "-", (True, True): "(+)", (False, True): "(-)"}
DEP_COLUMNS = ("ATOM", "NEEDED", "INSTALLED")
# BDEPEND and DEPEND both mean "to build it", RDEPEND and PDEPEND "to run it"
# (PDEPEND may merely be merged later), IDEPEND "while installing it".
DEP_WORDS = (("BD", "build"), ("RP", "run"), ("I", "install"))
DEP_ANY = "any of:"
MASK_COLUMNS = ("VERSION", "REPOSITORY", "KEYWORDS", "VISIBLE", "NOTE")
LICENSE_COLUMNS = ("VERSION", "REPOSITORY", "LICENSE", "ACCEPTED", "NOTE")
LICENSE_DETAILS = ("LICENSE", "GROUPS", "FILE")
USE_LEGEND = {"+": "+ enabled", "-": "- disabled", "(+)": "(+) forced", "(-)": "(-) masked", "*": "* differs from the installed build"}

EXAMPLES = (
    ("eb github-cli", "a package name; several matches list their atoms"),
    ("eb dev-util/github-cli", "a full category/name"),
    ("eb github-cli -u", "also the USE flags, as emerge would build it now"),
    ("eb github-cli -d", "also the dependencies, and what is installed for them"),
    ("eb github-cli -m", "also the masks and keywords of every version"),
    ("eb github-cli -l", "also the licences of every version"),
    ("eb github-cli --arch arm64", "judge KEYWORDS for another architecture"),
    ("eb github-cli --all-repos", "also overlays not configured here (via ebuilds.info)"),
    ("eb github-cli --offline", "the local Portage tree only, no network"),
)

NOT_SYNCED = "not synced"
NOT_CONFIGURED = "not configured"
NO_LONGER_IN_TREE = "installed (no longer in tree)"


class Style:
    """ANSI colours, only for a terminal and only without NO_COLOR."""

    CODES = {
        "bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33",
        "magenta": "35", "cyan": "36", "blue": "94",  # bright blue: 34 is unreadable on dark terminals
    }

    def __init__(self, stream):
        self.enabled = stream.isatty() and not os.environ.get("NO_COLOR")

    def __call__(self, text, color):
        if not (self.enabled and color and text):
            return text
        return f"\033[{self.CODES[color]}m{text}\033[0m"


def error(message):
    print(f"{Style(sys.stderr)(t('error:'), 'red')} {message}", file=sys.stderr)


def warning(message):
    print(f"{Style(sys.stderr)(t('warning:'), 'yellow')} {message}", file=sys.stderr)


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
            warning(t("ebuilds.info unavailable, showing local Portage tree only"))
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
    argparse._ = t  # its own words too: "usage:", "options:", "show this help message and exit"
    examples = [t("examples:")] + [f"  {command:<28} {t(text)}" for command, text in EXAMPLES]
    parser = Parser(
        prog="eb",
        usage=t("%(prog)s [options] PACKAGE\n       %(prog)s --list-repos"),
        description=t("Show which versions of a Gentoo package are available, installed and current."),
        epilog="\n".join(examples) + "\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        **options,
    )
    parser.add_argument(
        "package", nargs="?", metavar=t("PACKAGE"), help=t("package to look up: a name or category/name")
    )
    # A switch, not an option with a value: as "-s PACKAGE" it swallowed the
    # letter after it in a bundle such as -usd.
    parser.add_argument(
        "-s", "--search", action="store_true", help=t("ignored; kept so that 'eb -s PACKAGE' still works")
    )
    parser.add_argument(
        "-u", "--use", action="store_true", help=t("also show the USE flags, as emerge would build it now")
    )
    parser.add_argument(
        "-d", "--deps", action="store_true", help=t("also show the dependencies, and what is installed for them")
    )
    parser.add_argument(
        "-m", "--masks", action="store_true",
        help=t("also show why each version is visible to Portage or not: KEYWORDS, masks, what you accepted"),
    )
    parser.add_argument(
        "-l", "--licenses", action="store_true",
        help=t("also show the licences of every version and whether ACCEPT_LICENSE accepts them"),
    )
    parser.add_argument(
        "--list-repos", action="store_true", help=t("list the repositories Portage has configured")
    )
    parser.add_argument(
        "--arch", help=t("architecture to judge KEYWORDS for (default: ARCH from Portage)")
    )
    parser.add_argument(
        "--all-repos",
        action="store_true",
        help=t("also look at overlays known to ebuilds.info that are not configured here"),
    )
    parser.add_argument(
        "--offline", action="store_true", help=t("use the local Portage tree only, no network")
    )
    parser.add_argument("-V", "--version", action="version", version=f"eb {__version__}")

    args = parser.parse_args(argv)
    if args.list_repos and (args.package or args.use or args.deps or args.masks or args.licenses):
        parser.error(t("--list-repos takes no package, -u, -d, -m or -l"))
    if not args.list_repos and not args.package:
        parser.error(t("a package is required (or --list-repos)"))
    if args.offline and args.all_repos:
        parser.error(t("--all-repos needs ebuilds.info and cannot be combined with --offline"))
    return args


def main(argv=None):
    messages.LANG = messages.detect()
    args = parse_args(argv)
    if local.portage is None:
        error(t("python module 'portage' not available (are you on Gentoo?)"))
        return EXIT_ERROR
    try:
        if args.list_repos:
            return list_repos()
        return search(args)
    except KeyboardInterrupt:
        return EXIT_INTERRUPTED


def list_repos():
    style = Style(sys.stdout)
    repos = local.repositories()
    width = max(len(name) for name, _ in [(t("NAME"), ""), *repos]) + GAP
    print(style(t("NAME").ljust(width) + t("PATH"), "bold"))
    for name, path in repos:
        print(name.ljust(width) + path)
    return EXIT_OK


def search(args):
    query = args.package
    if not (ATOM.match(query) or NAME.match(query)):
        error(t("'{}' is not a package name or category/name").format(query))
        return EXIT_ERROR

    arch = args.arch or local.detect_arch()
    if args.arch:
        known = local.known_arches()
        if known and arch not in known:
            error(t("unknown architecture '{}'").format(arch))
            return EXIT_ERROR

    remote = None if args.offline else Remote()
    try:
        return report(query, arch, args.all_repos, remote, args.use, args.deps, args.masks, args.licenses)
    finally:
        if remote is not None:
            remote.close()


def report(query, arch, all_repos, remote, use=False, deps=False, masks=False, licenses=False):
    matches = local.resolve(query)
    if not matches and remote is not None:
        if "/" in query:
            # Possibly added to its repository after the last sync; the rows
            # gathered below decide whether it exists at all.
            matches = [query]
        elif all_repos:
            matches = remote.call("find", query) or []

    if not matches:
        error(t("package '{}' was not found").format(query))
        return EXIT_ERROR
    if len(matches) > 1:
        ambiguous(matches)
        return EXIT_AMBIGUOUS

    cp = matches[0]
    installed = sorted(local.installed(cp), key=lambda e: local.version_key(e.version), reverse=True)
    rows = gather(cp, arch, installed, all_repos, remote)

    if not rows:
        if remote is not None and remote.failed:
            error(t("ebuilds.info unavailable and local Portage tree has no ebuilds for {}").format(cp))
        else:
            error(t("package '{}' was not found").format(query))
        return EXIT_ERROR

    # None: not asked for. False: asked for, but nothing to describe (the
    # section says so), which is what the local.* functions answer with None.
    render(
        cp, arch, installed, rows,
        (local.use_flags(cp) or False) if use else None,
        (local.dependencies(cp) or False) if deps else None,
        (local.visibility(cp) or False) if masks else None,
        (local.licenses(cp) or False) if licenses else None,
    )
    return EXIT_OK


def ambiguous(matches):
    lines = [t("Multiple packages found:"), ""]
    lines += [f"  {cp}" for cp in matches]
    lines += ["", t("Use the full package atom, for example:"), "", f"  eb {matches[0]}"]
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


def render(cp, arch, installed, rows, use=None, deps=None, masks=None, licenses=None):
    """USE is a UseReport, DEPS a DepReport, MASKS a MaskReport, LICENSES a
    LicenseReport; None for a section not asked for, and False for one asked
    for that has nothing to describe."""
    style = Style(sys.stdout)
    out = ["", f"{style(cp, 'bold')} ({arch})", ""]
    out += table(rows, style)
    out.append("")
    out += summary(installed, rows, style)
    if masks is not None:
        out += [""] + masks_section(cp, masks, style)
    if licenses is not None:
        out += [""] + licenses_section(cp, licenses, style)
    if use is not None:
        # Wrapped to the terminal; a pipe or file gets every description whole.
        width = shutil.get_terminal_size().columns if sys.stdout.isatty() else None
        out += [""] + use_section(use, style, width)
    if deps is not None:
        out += [""] + deps_section(deps, style)
    print("\n".join(out))


def field(label, value, indent=""):
    """One 'Label:  value' line, the values of a block lined up in one column."""
    width = max(len(t(name)) for name in LABELS) + 2
    return f"{indent}{t(label) + ':':<{width}}{value}"


def table(rows, style):
    titles = [t(title) for title in COLUMNS]
    cells = [(r.ebuild.version, r.ebuild.slot, t(r.status), r.ebuild.repo, t(r.info)) for r in rows]
    widths = [max([len(title)] + [len(c[i]) for c in cells]) for i, title in enumerate(titles)]
    blank = " " * len(MARK)

    def line(gutter, values, colors):
        parts = [
            style(value, color) + " " * (width - len(value) + GAP)
            for value, color, width in zip(values, colors, widths)
        ]
        return (gutter + "".join(parts)).rstrip()

    lines = [style(line(blank, titles, [None] * len(COLUMNS)), "bold")]
    for row, values in zip(rows, cells):
        mine = row.info.startswith("installed")
        colors = ["cyan" if mine else None, None, STATUS_COLORS.get(row.status), None, "cyan" if mine else None]
        lines.append(line(MARK if mine else blank, values, colors))
    return lines


def summary(installed, rows, style):
    """The lines below the table: what is installed, the newest versions, and
    for every installed slot whether an update is waiting."""
    if installed:
        versions = ", ".join(f"{style(e.version, 'cyan')} ({e.repo})" for e in installed)
    else:
        versions = t("not installed")
    out = [field("Installed", versions)]

    # ebuilds.info may know a version newer than anything the local tree has.
    # It is a hint only: Portage cannot install it, so it never becomes Update.
    candidates = [r for r in rows if r.source == "tree" and not r.live]
    upstream = [r for r in rows if r.source == "remote" and not r.live]
    if upstream:
        best = max(upstream, key=lambda r: local.version_key(r.ebuild.version))
        if not candidates or newer(best.ebuild.version, newest(r.ebuild.version for r in candidates)):
            out.append(field("Newer upstream", f"{best.ebuild.version} ({best.ebuild.repo}, {t(best.info)})"))

    def paint(label, value):
        if label != "Status":
            return value
        if value.startswith(t("up to date")):
            return style(value, "green")
        if value.startswith(t("update available")):
            return style(value, "yellow")
        return value

    if not installed:
        stable, testing = latest(rows)
        out += [field("Latest stable", stable or t("none")), field("Latest testing", testing or t("none"))]
        return out + [field("Status", t("not installed"))]

    if len(installed) == 1:
        return out + [field(label, paint(label, value)) for label, value in assess(installed[0], rows)]

    # Several slots: each is judged against the ebuilds of its own slot.
    for ebuild in installed:
        out += ["", t("Slot {}:").format(ebuild.slot)]
        out += [field(label, paint(label, value), "  ") for label, value in assess(ebuild, rows)]
    return out


def latest(rows, slot=None):
    """(newest stable, newest testing) among the ebuilds Portage can install:
    from the local tree, not live, and of SLOT when one is given."""
    pool = [
        r for r in rows
        if r.source == "tree" and not r.live and (slot is None or r.ebuild.slot == slot)
    ]
    stable = newest(r.ebuild.version for r in pool if r.status == "stable")
    testing = newest(r.ebuild.version for r in pool if r.status == "testing")
    return stable, testing


def assess(ebuild, rows):
    """(label, value) summary lines for one installed version, judged against
    the ebuilds of its own slot."""
    own = next(
        r for r in rows
        if r.source in ("tree", "gone") and (r.ebuild.version, r.ebuild.repo) == (ebuild.version, ebuild.repo)
    )
    stable, testing = latest(rows, ebuild.slot)
    lines = [("Latest stable", stable or t("none")), ("Latest testing", testing or t("none"))]

    if own.live:
        return lines + [("Status", t("live ebuild installed"))]

    if own.source == "gone":
        lines.append(("Status", t("installed version no longer in tree")))
        if newer(stable, ebuild.version):
            lines.append(("Update", f"{ebuild.version} -> {stable}"))
        return lines

    # A newer stable is as much an update for someone on testing as a newer
    # testing version is. The same goes for a version installed although its
    # ebuild carries no keyword for this architecture (accepted with ** in
    # package.accept_keywords): the status says so in brackets.
    if own.status == "stable":
        target, channel = stable, ""
    else:
        target, channel = newest(v for v in (stable, testing) if v), f" ({t(own.status)})"

    if newer(target, ebuild.version):
        return lines + [("Status", t("update available") + channel), ("Update", f"{ebuild.version} -> {target}")]
    return lines + [("Status", t("up to date") + channel)]


def use_section(report, style, width=None):
    """The USE flags below the summary: plain flags first, then every USE_EXPAND
    group under its own heading. Enabled flags come before disabled ones, each
    with its description wrapped to WIDTH columns (None: never wrapped)."""
    if not report:
        return [field("USE flags", t("no ebuild in the local tree and not installed"))]

    what = describe_target(report)
    if not report.flags:
        return [field("USE flags", t("none for {}").format(what))]

    flags = sorted(report.flags, key=lambda f: (f.group, not f.enabled, f.value))
    signs = {f.name: USE_SIGNS[f.enabled, f.fixed] for f in flags}
    # As in emerge: a star on a flag the installed build was made without (or with).
    names = {f.name: f.value + ("*" if f.installed not in (None, f.enabled) else "") for f in flags}
    sign_width = max(len(s) for s in signs.values())
    name_width = max(len(n) for n in names.values())
    column = len(USE_INDENT) + sign_width + 1 + name_width + GAP

    def lines(flag):
        sign, name = signs[flag.name], names[flag.name]
        head = USE_INDENT + style(f"{sign:>{sign_width}} {name}", USE_COLORS[flag.enabled])
        if not flag.description:
            return [head]
        text = [flag.description]
        if width is not None and width > column + 20:
            text = textwrap.wrap(flag.description, width - column, break_on_hyphens=False)
        pad = " " * (name_width - len(name) + GAP)
        return [head + pad + text[0]] + [" " * column + more for more in text[1:]]

    out = [style(t("USE flags of {}:").format(what), "bold")]
    group = None
    for flag in flags:
        if flag.group != group:
            group = flag.group
            out += ["", USE_INDENT + style(group, "bold")] if group else [""]
        out += lines(flag)

    used = set(signs.values()) | ({"*"} if any(n.endswith("*") for n in names.values()) else set())
    out += ["", USE_INDENT + "   ".join(t(text) for key, text in USE_LEGEND.items() if key in used)]
    return out


def describe_target(report):
    ebuild = report.ebuild
    gone = t(", installed, no longer in tree") if report.installed_only else ""
    return f"{ebuild.version} ({ebuild.repo}{gone})"


def deps_section(report, style):
    """The dependencies below the summary, one row each: the atom, when it is
    needed, and what is installed for it. The members of a || group stay
    together under an 'any of:' line; blockers come last."""
    if not report:
        return [field("Dependencies", t("no ebuild in the local tree and not installed"))]
    what = describe_target(report)
    if report.deps is None:
        return [field("Dependencies", t("cannot be parsed for {}").format(what))]
    if not report.deps:
        return [field("Dependencies", t("none for {}").format(what))]

    deps = order_deps(report.deps)
    satisfied = {d.choice for d in deps if d.choice is not None and d.satisfied}
    cells = []
    for dep in deps:
        cells.append((dep.atom, needed(dep), installed_for(dep, dep.choice in satisfied)))

    member = USE_INDENT + "  "  # the members of a group sit under their 'any of:'
    prefixes = [member if d.choice is not None else USE_INDENT for d in deps]
    titles = [t(title) for title in DEP_COLUMNS]
    widths = [
        max([len(titles[0])] + [len(p) - len(USE_INDENT) + len(c[0]) for p, c in zip(prefixes, cells)]),
        max([len(titles[1])] + [len(c[1]) for c in cells]),
        max([len(titles[2])] + [len(c[2][0]) for c in cells]),
    ]

    def line(values, colors, prefix=USE_INDENT):
        # A deeper prefix eats into the first column, so the others stay aligned.
        first = widths[0] - (len(prefix) - len(USE_INDENT))
        parts = [style(v, c) + " " * (w - len(v) + GAP) for v, c, w in zip(values, colors, (first, *widths[1:]))]
        return (prefix + "".join(parts)).rstrip()

    out = [style(t("Dependencies of {}:").format(what), "bold"), ""]
    out.append(style(line(titles, [None] * 3), "bold"))
    group = None
    for dep, prefix, (atom, kind, (text, color)) in zip(deps, prefixes, cells):
        if dep.choice is not None and dep.choice != group:
            out.append(USE_INDENT + t(DEP_ANY))
        group = dep.choice
        out.append(line((atom, kind, text), (None, None, color), prefix))
    return out


def needed(dep):
    """The NEEDED column: build, run, install (any of them, comma-separated), or blocker."""
    if dep.blocker:
        return t("blocker")
    return ", ".join(t(word) for letters, word in DEP_WORDS if set(letters) & set(dep.kinds))


def order_deps(deps):
    """Blockers last; otherwise by package, with the members of a || group
    together, placed by the first of them."""
    first = {}
    for dep in deps:
        if dep.choice is not None:
            first.setdefault(dep.choice, local.Atom(dep.atom.lstrip("!")).cp)

    def key(dep):
        cp = first.get(dep.choice) or local.Atom(dep.atom.lstrip("!")).cp
        return (dep.blocker, cp, dep.choice or 0)

    return sorted(deps, key=key)  # stable, so the members of a group keep their order


def installed_for(dep, group_satisfied):
    """(text, colour) of the INSTALLED column for one dependency."""
    if dep.blocker:
        return (", ".join(dep.matching) + t(" (blocked)"), "yellow") if dep.matching else (t("none"), None)
    if dep.matching:
        return ", ".join(dep.matching), "cyan"
    # Unmet, which matters less when another member of its || group is met.
    if dep.present:
        return ", ".join(dep.present) + t(" (does not match)"), "dim" if group_satisfied else "yellow"
    return t("not installed"), "dim" if group_satisfied else "red"


def masks_section(cp, report, style):
    """Every ebuild of the tree with Portage's verdict: its KEYWORDS (the one
    for this architecture coloured), whether it is visible, and why not or
    what let it through. A package.mask comment follows its row."""
    if not report:
        return [field("Masks", t("no ebuild in the local tree"))]

    rows = sorted(report.rows, key=lambda v: v.ebuild.repo.lower())
    rows.sort(key=lambda v: local.version_key(v.ebuild.version), reverse=True)
    rows.sort(key=lambda v: not local.is_live(v.ebuild))
    titles = [t(title) for title in MASK_COLUMNS]
    cells = [
        (v.ebuild.version, v.ebuild.repo, v.ebuild.keywords or t("(none)"), t("yes") if v.visible else t("no"), note(v, report.arch))
        for v in rows
    ]
    widths = [max([len(title)] + [len(c[i]) for c in cells]) for i, title in enumerate(titles)]

    def line(values, colors):
        parts = [
            (paint_keywords(value, report.arch, style) if i == 2 else style(value, color))
            + " " * (width - len(value) + GAP)
            for i, (value, color, width) in enumerate(zip(values, colors, widths))
        ]
        return (USE_INDENT + "".join(parts)).rstrip()

    out = [style(t("Masks and keywords of {} (ACCEPT_KEYWORDS: {}):").format(cp, report.accept_keywords), "bold"), ""]
    out.append(style(line(titles, [None] * 5), "bold"))
    for row, values in zip(rows, cells):
        colors = [None, None, None, "green" if row.visible else "red", None]
        out.append(line(values, colors))
        for kind, comment, _ in row.reasons:
            if kind == "mask" and comment:
                out += [USE_INDENT + "  " + style(text, "dim") for text in comment.splitlines()]
    return out


def note(row, arch):
    """The NOTE cell: why Portage hides the ebuild, or what lets it through."""
    if row.visible:
        notes = [t("{} accepted in package.accept_keywords").format(", ".join(row.accepted))] if row.accepted else []
        return "; ".join(notes + ([t("unmasked in package.unmask")] if row.unmasked else []))
    notes = []
    for kind, text, where in row.reasons:
        if kind == "keyword":
            keyword = text[: -len(" keyword")] if text.endswith(" keyword") else text
            if keyword == "missing":
                notes.append(t("no keyword for {}").format(arch))
            elif keyword.startswith("~"):
                notes.append(t("testing keyword {}").format(keyword))
            else:
                notes.append(t("keyword {}").format(keyword))
        elif kind == "mask":
            notes.append(t("masked in {}").format(where) if where else t("masked in {}").format("package.mask"))
        elif kind == "license":
            notes.append(t("license {} not accepted").format(text))
        elif kind == "eapi":
            notes.append(t("EAPI {} not supported").format(text))
        else:
            notes.append(text)
    return "; ".join(notes)


def paint_keywords(keywords, arch, style):
    """KEYWORDS with the one that decides for ARCH coloured: stable green,
    testing yellow, -arch or -* red."""
    def paint(word):
        if word == arch:
            return style(word, "green")
        if word == f"~{arch}":
            return style(word, "yellow")
        if word in (f"-{arch}", "-*"):
            return style(word, "red")
        return word

    return " ".join(paint(word) for word in keywords.split(" "))


def licenses_section(cp, report, style):
    """Every ebuild of the tree with its LICENSE and whether this system
    accepts it, then every licence named with its groups and text file."""
    if not report:
        return [field("Licenses", t("no ebuild in the local tree"))]

    rows = sorted(report.rows, key=lambda r: r.ebuild.repo.lower())
    rows.sort(key=lambda r: local.version_key(r.ebuild.version), reverse=True)
    rows.sort(key=lambda r: not local.is_live(r.ebuild))
    cells = [
        (r.ebuild.version, r.ebuild.repo, r.text or t("(none)"), t("no") if r.missing else t("yes"), license_note(r))
        for r in rows
    ]
    out = [style(t("Licenses of {} (ACCEPT_LICENSE: {}):").format(cp, report.accept_license), "bold"), ""]
    out += grid([t(c) for c in LICENSE_COLUMNS], cells, [[None, None, None, "red" if r.missing else "green", None] for r in rows], style)

    details = [(name, " ".join(f"@{g}" for g in groups) or t("(none)"), path or t("(no file)")) for name, groups, path in report.licenses]
    if details:
        out += [""] + grid([t(c) for c in LICENSE_DETAILS], details, [[None] * 3] * len(details), style)
    return out


def license_note(row):
    notes = [t("{} not accepted").format(name) for name in row.missing]
    notes += [t("{} accepted in package.license").format(name) for name in row.by_user]
    return "; ".join(notes)


def grid(titles, cells, colors, style):
    """A small table: a bold header, then one line per row of CELLS, coloured
    per cell by COLORS, columns as wide as their longest value."""
    widths = [max([len(title)] + [len(c[i]) for c in cells]) for i, title in enumerate(titles)]

    def line(values, paint):
        parts = [style(v, c) + " " * (w - len(v) + GAP) for v, c, w in zip(values, paint, widths)]
        return (USE_INDENT + "".join(parts)).rstrip()

    return [style(line(titles, [None] * len(titles)), "bold")] + [line(v, c) for v, c in zip(cells, colors)]
