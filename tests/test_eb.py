"""Tests of the parts that need neither the Portage tree nor the network.

Only portage.versions (pure version arithmetic) is used, so the tests run on
any Gentoo system without reading /var/db. Run them with:

    python -m unittest
"""

import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from eb import cli, local, messages
from eb.local import Dependency, DepReport, Ebuild, License, LicenseReport, MaskReport, UseFlag, UseReport, Visibility


def ebuild(version, keywords="amd64", repo="gentoo", slot="0", properties=""):
    return Ebuild(version, slot, keywords, repo, properties)


ENGLISH = {"LANGUAGE": "", "LC_ALL": "C"}
POLISH = {"LANGUAGE": "", "LC_ALL": "pl_PL.UTF-8"}


def run(argv, lang=ENGLISH, **fakes):
    """(exit code, stdout, stderr) of cli.main with local.* replaced by FAKES,
    in English whatever the locale of the machine running the tests."""
    out, err = io.StringIO(), io.StringIO()
    patches = [mock.patch.object(local, name, value) for name, value in fakes.items()]
    with redirect_stdout(out), redirect_stderr(err), mock.patch.dict(os.environ, lang):
        for patch in patches:
            patch.start()
        try:
            code = cli.main(argv)
        finally:
            for patch in patches:
                patch.stop()
            messages.LANG = "en"  # main() picked the language; the next direct call expects English
    return code, out.getvalue(), err.getvalue()


class KeywordStatus(unittest.TestCase):
    """The table in docs/statuses.md, for amd64."""

    def test_rules(self):
        cases = [
            ("amd64 arm64 ~loong ppc64 ~riscv", "2.96.0", "stable"),
            ("~amd64 ~arm64 ~loong ~ppc64 ~riscv", "2.100.0", "testing"),
            ("-* amd64 ~arm arm64", "1.137.0", "stable"),
            ("-* arm64", "1.0", "unsupported"),
            ("~arm64 ~riscv", "1.0", "unsupported"),
            ("-amd64 ~arm64", "1.0", "unsupported"),
            ("", "9999", "live"),
            ("", "1.0", "unsupported"),
        ]
        for keywords, version, expected in cases:
            with self.subTest(keywords=keywords, version=version):
                self.assertEqual(local.keyword_status(ebuild(version, keywords), "amd64"), expected)

    def test_live(self):
        self.assertTrue(local.is_live(ebuild("9999", "")))
        self.assertTrue(local.is_live(ebuild("99999999", "")))
        self.assertTrue(local.is_live(ebuild("3.15.9999", "")))
        self.assertTrue(local.is_live(ebuild("9999-r1", "")))
        self.assertTrue(local.is_live(ebuild("1.0", "", properties="live")))
        self.assertFalse(local.is_live(ebuild("1.999", "")))
        self.assertFalse(local.is_live(ebuild("1.0", "")))

    def test_arch(self):
        self.assertEqual(local.keyword_status(ebuild("1.0", "~amd64 arm64"), "arm64"), "stable")
        self.assertEqual(local.keyword_status(ebuild("1.0", "~amd64 arm64"), "amd64"), "testing")

    def test_main_slot(self):
        self.assertEqual(local.main_slot("0/3"), "0")
        self.assertEqual(local.main_slot("3.14"), "3.14")
        self.assertEqual(local.main_slot(""), "0")


class Gather(unittest.TestCase):
    def test_order(self):
        tree = [
            ebuild("1.0", repo="guru"),
            ebuild("2.0"),
            ebuild("1.0"),
            ebuild("9999", ""),
            ebuild("1.0_rc1"),
            ebuild("1.0-r1"),
        ]
        with mock.patch.object(local, "available", return_value=tree):
            rows = cli.gather("x/y", "amd64", [], False, None)
        self.assertEqual(
            [(r.ebuild.version, r.ebuild.repo) for r in rows],
            [("9999", "gentoo"), ("2.0", "gentoo"), ("1.0-r1", "gentoo"), ("1.0", "gentoo"), ("1.0", "guru"), ("1.0_rc1", "gentoo")],
        )

    def test_installed_and_gone(self):
        tree = [ebuild("2.0"), ebuild("1.0")]
        installed = [ebuild("1.0"), ebuild("0.9", repo="guru")]
        with mock.patch.object(local, "available", return_value=tree):
            rows = cli.gather("x/y", "amd64", installed, False, None)
        self.assertEqual(
            [(r.ebuild.version, r.source, r.info) for r in rows],
            [("2.0", "tree", ""), ("1.0", "tree", "installed"), ("0.9", "gone", cli.NO_LONGER_IN_TREE)],
        )

    def test_same_version_other_repo_is_gone(self):
        tree = [ebuild("1.0")]
        installed = [ebuild("1.0", repo="guru")]
        with mock.patch.object(local, "available", return_value=tree):
            rows = cli.gather("x/y", "amd64", installed, False, None)
        self.assertEqual([(r.source, r.info) for r in rows], [("tree", ""), ("gone", cli.NO_LONGER_IN_TREE)])


class RemoteRows(unittest.TestCase):
    def test_not_configured(self):
        remote = [ebuild("2.0", repo="science"), ebuild("9999", "", repo="science")]
        rows = cli.remote_rows("science", remote, [], set(), {"gentoo"}, "amd64")
        self.assertEqual([r.info for r in rows], [cli.NOT_CONFIGURED] * 2)
        self.assertEqual([r.status for r in rows], ["stable", "live"])

    def test_not_synced_skips_known_and_dropped(self):
        tree = [ebuild("2.0"), ebuild("1.5")]
        in_tree = {("2.0", "gentoo"), ("1.5", "gentoo")}
        remote = [ebuild("2.1"), ebuild("2.0"), ebuild("1.0"), ebuild("9999", "")]
        rows = cli.remote_rows("gentoo", remote, tree, in_tree, {"gentoo"}, "amd64")
        # 2.0 is local already; 1.0 is older than everything local, so it was
        # dropped locally and the index is behind; 9999 is live and never judged old.
        self.assertEqual([(r.ebuild.version, r.info) for r in rows], [("2.1", cli.NOT_SYNCED), ("9999", cli.NOT_SYNCED)])


class Assess(unittest.TestCase):
    """The seven variants of docs/statuses.md."""

    def rows(self, tree, installed):
        with mock.patch.object(local, "available", return_value=tree):
            return cli.gather("x/y", "amd64", installed, False, None)

    def assess(self, tree, installed):
        return cli.assess(installed, self.rows(tree, [installed]))

    def test_live(self):
        lines = self.assess([ebuild("9999", ""), ebuild("1.0")], ebuild("9999", ""))
        self.assertEqual(lines[2:], [("Status", "live ebuild installed")])

    def test_gone(self):
        lines = self.assess([ebuild("2.0")], ebuild("1.0"))
        self.assertEqual(lines[2:], [("Status", "installed version no longer in tree"), ("Update", "1.0 -> 2.0")])
        lines = self.assess([ebuild("2.0", "~amd64")], ebuild("1.0"))
        self.assertEqual(lines[2:], [("Status", "installed version no longer in tree")])

    def test_testing_update(self):
        lines = self.assess([ebuild("2.0", "~amd64"), ebuild("1.0", "~amd64")], ebuild("1.0", "~amd64"))
        self.assertEqual(lines[2:], [("Status", "update available (testing)"), ("Update", "1.0 -> 2.0")])
        # A newer stable counts as an update for testing too.
        lines = self.assess([ebuild("2.0"), ebuild("1.0", "~amd64")], ebuild("1.0", "~amd64"))
        self.assertEqual(lines[2:], [("Status", "update available (testing)"), ("Update", "1.0 -> 2.0")])

    def test_testing_current(self):
        lines = self.assess([ebuild("1.0", "~amd64"), ebuild("0.9")], ebuild("1.0", "~amd64"))
        self.assertEqual(lines, [("Latest stable", "0.9"), ("Latest testing", "1.0"), ("Status", "up to date (testing)")])

    def test_stable_update(self):
        lines = self.assess([ebuild("3.0", "~amd64"), ebuild("2.0"), ebuild("1.0")], ebuild("1.0"))
        self.assertEqual(lines[2:], [("Status", "update available"), ("Update", "1.0 -> 2.0")])

    def test_stable_current(self):
        lines = self.assess([ebuild("3.0", "~amd64"), ebuild("2.0")], ebuild("2.0"))
        self.assertEqual(lines, [("Latest stable", "2.0"), ("Latest testing", "3.0"), ("Status", "up to date")])

    def test_unsupported(self):
        lines = self.assess([ebuild("2.0", "~amd64"), ebuild("1.0", "arm64")], ebuild("1.0", "arm64"))
        self.assertEqual(lines[2:], [("Status", "update available (unsupported)"), ("Update", "1.0 -> 2.0")])
        lines = self.assess([ebuild("1.0", "arm64")], ebuild("1.0", "arm64"))
        self.assertEqual(lines[2:], [("Status", "up to date (unsupported)")])

    def test_never_downgrades(self):
        lines = self.assess([ebuild("2.0", "~amd64"), ebuild("1.0")], ebuild("2.0", "~amd64"))
        self.assertEqual(lines[2:], [("Status", "up to date (testing)")])

    def test_own_slot_only(self):
        tree = [ebuild("3.14.7", slot="3.14"), ebuild("3.13.15", slot="3.13"), ebuild("3.13.14", slot="3.13")]
        lines = self.assess(tree, ebuild("3.13.15", slot="3.13"))
        self.assertEqual(lines, [("Latest stable", "3.13.15"), ("Latest testing", "none"), ("Status", "up to date")])

    def test_remote_is_never_an_update(self):
        tree = [ebuild("1.0")]
        rows = self.rows(tree, [ebuild("1.0")])
        rows += cli.remote_rows("gentoo", [ebuild("2.0")], tree, {("1.0", "gentoo")}, {"gentoo"}, "amd64")
        self.assertEqual(cli.assess(ebuild("1.0"), rows)[2:], [("Status", "up to date")])


class Render(unittest.TestCase):
    """cli.main end to end, with the Portage tree replaced by fakes. Output is
    not a terminal here, so no colour codes appear."""

    GITHUB_CLI = [
        ebuild("9999", ""),
        ebuild("2.100.0", "~amd64"),
        ebuild("2.98.0", "~amd64"),
        ebuild("2.96.0"),
    ]

    def test_readme_example(self):
        code, out, err = run(
            ["github-cli", "--offline"],
            resolve=lambda q: ["dev-util/github-cli"],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [ebuild("2.96.0")],
            available=lambda cp: self.GITHUB_CLI,
        )
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out,
            "\n"
            "dev-util/github-cli (amd64)\n"
            "\n"
            "  VERSION  SLOT  STATUS   REPOSITORY  INFO\n"
            "  9999     0     live     gentoo\n"
            "  2.100.0  0     testing  gentoo\n"
            "  2.98.0   0     testing  gentoo\n"
            "* 2.96.0   0     stable   gentoo      installed\n"
            "\n"
            "Installed:      2.96.0 (gentoo)\n"
            "Latest stable:  2.96.0\n"
            "Latest testing: 2.100.0\n"
            "Status:         up to date\n",
        )

    def test_not_installed(self):
        code, out, _ = run(
            ["dev-util/github-cli", "--offline"],
            resolve=lambda q: [q],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [],
            available=lambda cp: self.GITHUB_CLI,
        )
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("Installed:      not installed\nLatest stable:  2.96.0\nLatest testing: 2.100.0\nStatus:         not installed\n"))

    def test_several_slots(self):
        tree = [
            ebuild("3.14.9999", "", slot="3.14"),
            ebuild("3.14.7", slot="3.14"),
            ebuild("3.13.16", "~amd64", slot="3.13"),
            ebuild("3.13.15", slot="3.13"),
            ebuild("0.3.14.7", "~amd64", slot="3.14t"),
        ]
        code, out, _ = run(
            ["dev-lang/python", "--offline"],
            resolve=lambda q: [q],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [ebuild("3.14.7", slot="3.14"), ebuild("3.13.15", slot="3.13")],
            available=lambda cp: tree,
        )
        self.assertEqual(code, 0)
        self.assertTrue(
            out.endswith(
                "Installed:      3.14.7 (gentoo), 3.13.15 (gentoo)\n"
                "\n"
                "Slot 3.14:\n"
                "  Latest stable:  3.14.7\n"
                "  Latest testing: none\n"
                "  Status:         up to date\n"
                "\n"
                "Slot 3.13:\n"
                "  Latest stable:  3.13.15\n"
                "  Latest testing: 3.13.16\n"
                "  Status:         up to date\n"
            ),
            out,
        )

    def test_ambiguous(self):
        code, out, err = run(["1password", "--offline"], resolve=lambda q: ["acct-group/1password", "gui-apps/1password"], detect_arch=lambda: "amd64")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("  acct-group/1password\n  gui-apps/1password\n", err)
        self.assertIn("  eb acct-group/1password\n", err)

    def test_not_found(self):
        code, _, err = run(["nosuch", "--offline"], resolve=lambda q: [], detect_arch=lambda: "amd64")
        self.assertEqual(code, 1)
        self.assertEqual(err, "error: package 'nosuch' was not found\n")

    def test_bad_name(self):
        code, _, err = run(["bad//x", "--offline"], detect_arch=lambda: "amd64")
        self.assertEqual(code, 1)
        self.assertIn("is not a package name", err)

    def test_unknown_arch(self):
        code, _, err = run(["x", "--arch", "bogus"], known_arches=lambda: {"amd64"})
        self.assertEqual(code, 1)
        self.assertEqual(err, "error: unknown architecture 'bogus'\n")

    def test_interrupt(self):
        with mock.patch.object(cli, "search", side_effect=KeyboardInterrupt):
            code, _, _ = run(["x"])
        self.assertEqual(code, cli.EXIT_INTERRUPTED)

    def test_list_repos(self):
        code, out, _ = run(["--list-repos"], repositories=lambda: [("gentoo", "/var/db/repos/gentoo"), ("overlay-nuda", "/x")])
        self.assertEqual(code, 0)
        self.assertEqual(out, "NAME          PATH\ngentoo        /var/db/repos/gentoo\noverlay-nuda  /x\n")


class UseFlags(unittest.TestCase):
    """The USE section of -u, with local.use_flags replaced by a ready report."""

    def flag(self, name, enabled, fixed=False, installed=None, description="", group=""):
        return UseFlag(name, enabled, fixed, installed, description, group)

    def section(self, report, width=None):
        return cli.use_section(report, cli.Style(io.StringIO()), width)

    def test_layout(self):
        report = UseReport(
            ebuild("3.14.7", slot="3.14"),
            False,
            (
                self.flag("tk", False, installed=False, description="Add support for Tk GUI toolkit"),
                self.flag("ssl", True, installed=True, description="Add support for SSL/TLS connections"),
                self.flag("jit", False, fixed=True, installed=False, description="Enable experimental JIT"),
                self.flag("gdbm", True, installed=False, description="Add support for sys-libs/gdbm"),
                self.flag("llvm_slot_19", True, installed=True, description="Use LLVM 19.", group="LLVM_SLOT"),
                self.flag("llvm_slot_18", False, installed=True, group="LLVM_SLOT"),
                self.flag("abi_x86_64", True, fixed=True, installed=True, description="64-bit", group="ABI_X86"),
            ),
        )
        self.assertEqual(
            self.section(report),
            [
                "USE flags of 3.14.7 (gentoo):",
                "",
                "    + gdbm*  Add support for sys-libs/gdbm",
                "    + ssl    Add support for SSL/TLS connections",
                "  (-) jit    Enable experimental JIT",
                "    - tk     Add support for Tk GUI toolkit",
                "",
                "  ABI_X86",
                "  (+) 64     64-bit",
                "",
                "  LLVM_SLOT",
                "    + 19     Use LLVM 19.",
                "    - 18*",
                "",
                "  + enabled   - disabled   (+) forced   (-) masked   * differs from the installed build",
            ],
        )

    def test_legend_lists_only_what_appears(self):
        report = UseReport(ebuild("1.0"), False, (self.flag("doc", True), self.flag("test", False)))
        self.assertEqual(self.section(report)[-1], "  + enabled   - disabled")
        # Not installed: nothing to differ from, so no star anywhere.
        self.assertNotIn("*", "".join(self.section(report)))

    def test_wrapping(self):
        text = "Enable Adaptive Multi-Rate Audio support via media-libs/opencore-amr and more words"
        report = UseReport(ebuild("1.0"), False, (self.flag("amr", False, description=text),))
        lines = self.section(report, width=50)
        self.assertEqual(
            lines[2:5],
            [
                "  - amr  Enable Adaptive Multi-Rate Audio support",
                "         via media-libs/opencore-amr and more",
                "         words",
            ],
        )
        # Too narrow to wrap sensibly: every description stays on one line.
        self.assertEqual(self.section(report, width=20)[2], "  - amr  " + text)

    def test_no_flags(self):
        self.assertEqual(self.section(UseReport(ebuild("1.0"), False, ())), ["USE flags:      none for 1.0 (gentoo)"])
        gone = UseReport(ebuild("1.0", repo="guru"), True, ())
        self.assertEqual(self.section(gone), ["USE flags:      none for 1.0 (guru, installed, no longer in tree)"])
        self.assertEqual(self.section(None), ["USE flags:      no ebuild in the local tree and not installed"])

    def test_colours(self):
        stream = io.StringIO()
        stream.isatty = lambda: True
        report = UseReport(ebuild("1.0"), False, (self.flag("doc", True), self.flag("test", False)))
        with mock.patch.dict("os.environ", {"NO_COLOR": ""}):
            lines = cli.use_section(report, cli.Style(stream))
        self.assertEqual(lines[2], "  \033[31m+ doc\033[0m")
        self.assertEqual(lines[3], "  \033[94m- test\033[0m")

    def test_end_to_end(self):
        report = UseReport(ebuild("2.96.0"), False, (self.flag("doc", True, description="Add extra documentation"),))
        code, out, err = run(
            ["github-cli", "--offline", "-u"],
            resolve=lambda q: ["dev-util/github-cli"],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [ebuild("2.96.0")],
            available=lambda cp: [ebuild("2.96.0")],
            use_flags=lambda cp: report,
        )
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(
            out.endswith(
                "Status:         up to date\n"
                "\n"
                "USE flags of 2.96.0 (gentoo):\n"
                "\n"
                "  + doc  Add extra documentation\n"
                "\n"
                "  + enabled\n"
            ),
            out,
        )

    def test_without_u_nothing_is_read(self):
        with mock.patch.object(local, "use_flags", side_effect=AssertionError("must not be called")):
            code, out, _ = run(
                ["github-cli", "--offline"],
                resolve=lambda q: ["dev-util/github-cli"],
                detect_arch=lambda: "amd64",
                installed=lambda cp: [],
                available=lambda cp: [ebuild("2.96.0")],
            )
        self.assertEqual(code, 0)
        self.assertNotIn("USE", out)

    def test_expand_group(self):
        groups = ["PYTHON_TARGETS", "PYTHON_SINGLE_TARGET", "ABI_X86", "LLVM_SLOT"]
        self.assertEqual(local.expand_group("python_targets_python3_14", groups), "PYTHON_TARGETS")
        self.assertEqual(local.expand_group("python_single_target_python3_14", groups), "PYTHON_SINGLE_TARGET")
        self.assertEqual(local.expand_group("abi_x86_64", groups), "ABI_X86")
        self.assertEqual(local.expand_group("doc", groups), "")
        self.assertEqual(local.expand_group("abi_x86", groups), "")

    def test_parse_desc(self):
        lines = [
            "# Copyright 1999-2026 Gentoo Authors",
            "",
            "doc - Add extra documentation (API, Javadoc, etc)",
            "python3_14 - Build with Python 3.14",
            "dev-lang/python:tk - Add support for Tk GUI toolkit",
            "garbage line without separator",
        ]
        self.assertEqual(
            local.parse_desc(lines),
            {
                "doc": "Add extra documentation (API, Javadoc, etc)",
                "python3_14": "Build with Python 3.14",
                "dev-lang/python:tk": "Add support for Tk GUI toolkit",
            },
        )
        self.assertEqual(local.read_desc("/nonexistent/use.desc"), {})


class Dependencies(unittest.TestCase):
    """The dependency section of -d, with local.dependencies replaced by a ready report."""

    def dep(self, atom, kinds, matching=(), present=None, blocker=False, choice=None):
        present = matching if present is None else present
        return Dependency(atom, kinds, tuple(matching), tuple(present), blocker, choice)

    def section(self, report):
        return cli.deps_section(report, cli.Style(io.StringIO()))

    def test_layout(self):
        report = DepReport(
            ebuild("3.14.7", slot="3.14"),
            False,
            (
                self.dep("virtual/pkgconfig", "B", ["3"]),
                self.dep("!<sys-apps/shadow-4.7-r2", "R", [], ["4.5"], blocker=True),
                self.dep("app-arch/bzip2:=", "DR", ["1.0.8-r5"]),
                self.dep(">=dev-build/autoconf-2.73:2.73", "B", [], ["2.72-r7"], choice=1),
                self.dep(">=dev-build/autoconf-2.72-r1:2.72", "B", ["2.72-r7"], choice=1),
                self.dep("dev-python/ensurepip-pip", "P", []),
                self.dep("!app-arch/hardlink", "R", ["1.3"], blocker=True),
                self.dep("dev-libs/libffi:=", "DR", [], ["3.4"]),
            ),
        )
        self.assertEqual(
            self.section(report),
            [
                "Dependencies of 3.14.7 (gentoo):",
                "",
                "  ATOM                                 NEEDED      INSTALLED",
                "  app-arch/bzip2:=                     build, run  1.0.8-r5",
                "  any of:",
                "    >=dev-build/autoconf-2.73:2.73     build       2.72-r7 (does not match)",
                "    >=dev-build/autoconf-2.72-r1:2.72  build       2.72-r7",
                "  dev-libs/libffi:=                    build, run  3.4 (does not match)",
                "  dev-python/ensurepip-pip             run         not installed",
                "  virtual/pkgconfig                    build       3",
                "  !app-arch/hardlink                   blocker     1.3 (blocked)",
                "  !<sys-apps/shadow-4.7-r2             blocker     none",
            ],
        )

    def test_needed(self):
        self.assertEqual(cli.needed(self.dep("a/b", "B")), "build")
        self.assertEqual(cli.needed(self.dep("a/b", "DR")), "build, run")
        self.assertEqual(cli.needed(self.dep("a/b", "BDRPI")), "build, run, install")
        self.assertEqual(cli.needed(self.dep("a/b", "P")), "run")
        self.assertEqual(cli.needed(self.dep("!a/b", "R", blocker=True)), "blocker")

    def test_colours(self):
        met = self.dep("a/b", "R", ["1"])
        unmet = self.dep("a/c", "R", [])
        mismatch = self.dep(">=a/d-2", "R", [], ["1"])
        blocked = self.dep("!a/e", "R", ["1"], blocker=True)
        self.assertEqual(cli.installed_for(met, False), ("1", "cyan"))
        self.assertEqual(cli.installed_for(unmet, False), ("not installed", "red"))
        self.assertEqual(cli.installed_for(mismatch, False), ("1 (does not match)", "yellow"))
        self.assertEqual(cli.installed_for(blocked, False), ("1 (blocked)", "yellow"))
        # An unmet member of a || group that another member meets is a footnote.
        self.assertEqual(cli.installed_for(unmet, True), ("not installed", "dim"))
        self.assertEqual(cli.installed_for(mismatch, True), ("1 (does not match)", "dim"))

    def test_unmet_group_stays_loud(self):
        report = DepReport(
            ebuild("1.0"),
            False,
            (self.dep("a/x", "R", [], choice=1), self.dep("a/y", "R", [], ["0.9"], choice=1)),
        )
        stream = io.StringIO()
        stream.isatty = lambda: True
        with mock.patch.dict("os.environ", {"NO_COLOR": ""}):
            lines = cli.deps_section(report, cli.Style(stream))
        self.assertIn("\033[31mnot installed\033[0m", lines[4])
        self.assertIn("\033[33m0.9 (does not match)\033[0m", lines[5])

    def test_nothing(self):
        self.assertEqual(self.section(DepReport(ebuild("1.0"), False, ())), ["Dependencies:   none for 1.0 (gentoo)"])
        self.assertEqual(self.section(DepReport(ebuild("1.0"), False, None)), ["Dependencies:   cannot be parsed for 1.0 (gentoo)"])
        self.assertEqual(self.section(None), ["Dependencies:   no ebuild in the local tree and not installed"])

    def test_flatten(self):
        tree = ["a/b", ["||", "c/d", "e/f"], ["g/h", ["||", "i/j"]], "k/l"]
        counter = [0]
        self.assertEqual(
            list(local.flatten_deps(tree, counter)),
            [("a/b", None), ("c/d", 1), ("e/f", 1), ("g/h", None), ("i/j", 2), ("k/l", None)],
        )
        self.assertEqual(list(local.flatten_deps(["x/y"], counter)), [("x/y", None)])
        self.assertEqual(counter, [2])

    def test_end_to_end(self):
        report = DepReport(ebuild("2.96.0"), False, (self.dep("dev-lang/go", "B", ["1.25"]),))
        code, out, err = run(
            ["github-cli", "--offline", "-d"],
            resolve=lambda q: ["dev-util/github-cli"],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [ebuild("2.96.0")],
            available=lambda cp: [ebuild("2.96.0")],
            dependencies=lambda cp: report,
        )
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(
            out.endswith(
                "Status:         up to date\n"
                "\n"
                "Dependencies of 2.96.0 (gentoo):\n"
                "\n"
                "  ATOM         NEEDED  INSTALLED\n"
                "  dev-lang/go  build   1.25\n"
            ),
            out,
        )

    def test_use_then_deps(self):
        code, out, _ = run(
            ["x/y", "--offline", "-u", "-d"],
            resolve=lambda q: [q],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [],
            available=lambda cp: [ebuild("1.0")],
            use_flags=lambda cp: UseReport(ebuild("1.0"), False, ()),
            dependencies=lambda cp: DepReport(ebuild("1.0"), False, ()),
        )
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("USE flags:      none for 1.0 (gentoo)\n\nDependencies:   none for 1.0 (gentoo)\n"), out)


class Masks(unittest.TestCase):
    """The masks section of -m, with local.visibility replaced by a ready report."""

    def row(self, version, keywords, visible, reasons=(), accepted=(), unmasked=False, repo="gentoo"):
        return Visibility(ebuild(version, keywords, repo=repo), visible, tuple(reasons), tuple(accepted), unmasked)

    def section(self, report, cp="x/y"):
        return cli.masks_section(cp, report, cli.Style(io.StringIO()))

    def test_layout(self):
        comment = "# Someone <someone@gentoo.org> (2026-09-06)\n# Needs fixes, bug #1"
        report = MaskReport("amd64", "amd64", (
            self.row("0.14.7", "~alpha amd64 x86", True),
            self.row("0.16.2", "~amd64 ~x86", False, [("mask", comment, "gentoo::profiles/package.mask"), ("keyword", "~amd64 keyword", "")]),
            self.row("9999", "", False, [("keyword", "missing keyword", "")]),
            self.row("0.15.0", "~amd64", True, accepted=["~amd64"], repo="guru"),
            self.row("0.13.0", "-* amd64", True, unmasked=True),
            self.row("0.12.0", "-amd64 x86", False, [("keyword", "-amd64 keyword", "")]),
            self.row("0.11.0", "amd64", False, [("license", "EULA", ""), ("eapi", "9", "")]),
        ))
        self.assertEqual(
            self.section(report),
            [
                "Masks and keywords of x/y (ACCEPT_KEYWORDS: amd64):",
                "",
                "  VERSION  REPOSITORY  KEYWORDS          VISIBLE  NOTE",
                "  9999     gentoo      (none)            no       no keyword for amd64",
                "  0.16.2   gentoo      ~amd64 ~x86       no       masked in gentoo::profiles/package.mask; testing keyword ~amd64",
                "    # Someone <someone@gentoo.org> (2026-09-06)",
                "    # Needs fixes, bug #1",
                "  0.15.0   guru        ~amd64            yes      ~amd64 accepted in package.accept_keywords",
                "  0.14.7   gentoo      ~alpha amd64 x86  yes",
                "  0.13.0   gentoo      -* amd64          yes      unmasked in package.unmask",
                "  0.12.0   gentoo      -amd64 x86        no       keyword -amd64",
                "  0.11.0   gentoo      amd64             no       license EULA not accepted; EAPI 9 not supported",
            ],
        )

    def test_colours(self):
        stream = io.StringIO()
        stream.isatty = lambda: True
        style = cli.Style(stream)
        with mock.patch.dict("os.environ", {"NO_COLOR": ""}):
            self.assertEqual(cli.paint_keywords("~alpha amd64 ~x86", "amd64", style), "~alpha \033[32mamd64\033[0m ~x86")
            self.assertEqual(cli.paint_keywords("~amd64 x86", "amd64", style), "\033[33m~amd64\033[0m x86")
            self.assertEqual(cli.paint_keywords("-* x86", "amd64", style), "\033[31m-*\033[0m x86")
            lines = cli.masks_section("x/y", MaskReport("amd64", "amd64", (self.row("1.0", "amd64", True),)), style)
        self.assertIn("\033[32myes\033[0m", lines[3])

    def test_nothing(self):
        self.assertEqual(self.section(None), ["Masks:          no ebuild in the local tree"])

    def test_short_location(self):
        repos = [("gentoo", "/var/db/repos/gentoo"), ("guru", "/var/db/repos/guru/")]
        with mock.patch.object(local, "repositories", return_value=repos):
            self.assertEqual(local.short_location("/var/db/repos/gentoo/profiles/package.mask"), "gentoo::profiles/package.mask")
            self.assertEqual(local.short_location("/var/db/repos/guru/profiles/package.mask"), "guru::profiles/package.mask")
            self.assertEqual(local.short_location("/etc/portage/package.mask/foo"), "/etc/portage/package.mask/foo")

    def test_end_to_end(self):
        report = MaskReport("amd64", "amd64", (self.row("2.96.0", "amd64", True),))
        code, out, err = run(
            ["github-cli", "--offline", "-m"],
            resolve=lambda q: ["dev-util/github-cli"],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [ebuild("2.96.0")],
            available=lambda cp: [ebuild("2.96.0")],
            visibility=lambda cp: report,
        )
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(
            out.endswith(
                "Status:         up to date\n"
                "\n"
                "Masks and keywords of dev-util/github-cli (ACCEPT_KEYWORDS: amd64):\n"
                "\n"
                "  VERSION  REPOSITORY  KEYWORDS  VISIBLE  NOTE\n"
                "  2.96.0   gentoo      amd64     yes\n"
            ),
            out,
        )

    def test_sections_without_anything_to_describe(self):
        """A package with no ebuild in the tree still gets every asked-for
        section, each saying so."""
        code, out, _ = run(
            ["x/y", "--offline", "-udml"],
            resolve=lambda q: [q],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [ebuild("1.0")],
            available=lambda cp: [],
            use_flags=lambda cp: None,
            dependencies=lambda cp: None,
            visibility=lambda cp: None,
            licenses=lambda cp: None,
        )
        self.assertEqual(code, 0)
        self.assertTrue(
            out.endswith(
                "\nMasks:          no ebuild in the local tree\n"
                "\nLicenses:       no ebuild in the local tree\n"
                "\nUSE flags:      no ebuild in the local tree and not installed\n"
                "\nDependencies:   no ebuild in the local tree and not installed\n"
            ),
            out,
        )


class Licenses(unittest.TestCase):
    """The licences section of -l, with local.licenses replaced by a ready report."""

    def row(self, version, text, missing=(), by_user=(), repo="gentoo"):
        return License(ebuild(version, repo=repo), text, tuple(missing), tuple(by_user))

    def section(self, report):
        return cli.licenses_section("x/y", report, cli.Style(io.StringIO()))

    def test_layout(self):
        report = LicenseReport(
            "@FREE",
            (
                self.row("1.0", "MIT (MPL-1.1 | GPL-2)"),
                self.row("2.0", "EULA", missing=["EULA"], repo="guru"),
                self.row("3.0", "EULA MIT", by_user=["EULA"]),
                self.row("9999", ""),
            ),
            (
                ("EULA", (), ""),
                ("GPL-2", ("GPL-COMPATIBLE", "OSI-APPROVED-FREE"), "/var/db/repos/gentoo/licenses/GPL-2"),
                ("MIT", ("COPYFREE",), "/var/db/repos/gentoo/licenses/MIT"),
            ),
        )
        self.assertEqual(
            self.section(report),
            [
                "Licenses of x/y (ACCEPT_LICENSE: @FREE):",
                "",
                "  VERSION  REPOSITORY  LICENSE                ACCEPTED  NOTE",
                "  9999     gentoo      (none)                 yes",
                "  3.0      gentoo      EULA MIT               yes       EULA accepted in package.license",
                "  2.0      guru        EULA                   no        EULA not accepted",
                "  1.0      gentoo      MIT (MPL-1.1 | GPL-2)  yes",
                "",
                "  LICENSE  GROUPS                              FILE",
                "  EULA     (none)                              (no file)",
                "  GPL-2    @GPL-COMPATIBLE @OSI-APPROVED-FREE  /var/db/repos/gentoo/licenses/GPL-2",
                "  MIT      @COPYFREE                           /var/db/repos/gentoo/licenses/MIT",
            ],
        )

    def test_colours(self):
        stream = io.StringIO()
        stream.isatty = lambda: True
        report = LicenseReport("@FREE", (self.row("1.0", "MIT"), self.row("2.0", "EULA", missing=["EULA"])), ())
        with mock.patch.dict("os.environ", {"NO_COLOR": ""}):
            lines = cli.licenses_section("x/y", report, cli.Style(stream))
        self.assertIn("\033[31mno\033[0m", lines[3])
        self.assertIn("\033[32myes\033[0m", lines[4])

    def test_nothing(self):
        self.assertEqual(self.section(None), ["Licenses:       no ebuild in the local tree"])

    def test_format_license(self):
        self.assertEqual(local.format_license(["MIT", "BSD", "MIT"]), "MIT BSD")
        self.assertEqual(local.format_license(["GPL-2", ["||", "MPL-1.1", "GPL-2"]]), "GPL-2 (MPL-1.1 | GPL-2)")
        self.assertEqual(local.format_license(["A", ["B", "C"]]), "A B C")
        self.assertEqual(local.format_license([]), "")

    def test_end_to_end(self):
        report = LicenseReport("@FREE", (self.row("2.96.0", "MIT"),), (("MIT", ("COPYFREE",), "/var/db/repos/gentoo/licenses/MIT"),))
        code, out, err = run(
            ["github-cli", "--offline", "-l"],
            resolve=lambda q: ["dev-util/github-cli"],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [ebuild("2.96.0")],
            available=lambda cp: [ebuild("2.96.0")],
            licenses=lambda cp: report,
        )
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(
            out.endswith(
                "Status:         up to date\n"
                "\n"
                "Licenses of dev-util/github-cli (ACCEPT_LICENSE: @FREE):\n"
                "\n"
                "  VERSION  REPOSITORY  LICENSE  ACCEPTED  NOTE\n"
                "  2.96.0   gentoo      MIT      yes\n"
                "\n"
                "  LICENSE  GROUPS     FILE\n"
                "  MIT      @COPYFREE  /var/db/repos/gentoo/licenses/MIT\n"
            ),
            out,
        )


class Arguments(unittest.TestCase):
    def parse(self, argv):
        with redirect_stderr(io.StringIO()) as err:
            try:
                return cli.parse_args(argv), None
            except SystemExit as exc:
                return None, (exc.code, err.getvalue())

    def test_positional_and_option(self):
        self.assertEqual(self.parse(["foo"])[0].package, "foo")
        self.assertEqual(self.parse(["-s", "foo"])[0].package, "foo")
        self.assertEqual(self.parse(["--search", "foo", "--arch", "arm64"])[0].arch, "arm64")

    def test_use_and_deps(self):
        args = self.parse(["foo"])[0]
        self.assertEqual((args.use, args.deps), (False, False))
        self.assertTrue(self.parse(["foo", "-u"])[0].use)
        self.assertTrue(self.parse(["--use", "foo", "--offline"])[0].use)
        self.assertTrue(self.parse(["foo", "-d"])[0].deps)
        args = self.parse(["-ud", "foo"])[0]
        self.assertEqual((args.use, args.deps), (True, True))
        # -s takes no value, so it can sit anywhere in a bundle.
        for argv in (["-usdml", "foo"], ["-ldmus", "foo"], ["-sud", "-ml", "foo"], ["foo", "-udslm"]):
            with self.subTest(argv=argv):
                args = self.parse(argv)[0]
                self.assertEqual((args.package, args.use, args.deps, args.masks, args.licenses), ("foo", True, True, True, True))

    def test_errors_exit_1(self):
        for argv, text in [
            ([], "a package is required"),
            (["a", "-s", "b"], "unrecognized"),
            (["--list-repos", "a"], "takes no package"),
            (["--list-repos", "-u"], "takes no package"),
            (["--list-repos", "-d"], "takes no package"),
            (["--list-repos", "-m"], "takes no package"),
            (["--list-repos", "-l"], "takes no package"),
            (["a", "--offline", "--all-repos"], "cannot be combined"),
            (["--bogus"], "unrecognized"),
        ]:
            with self.subTest(argv=argv):
                _, (code, err) = self.parse(argv)
                self.assertEqual(code, 1)
                self.assertIn(text, err)
                self.assertIn("usage: eb", err)


class Polish(unittest.TestCase):
    """Everything printed is Polish when the locale is; the data is the same."""

    def test_detect(self):
        self.assertEqual(messages.detect({}), "en")
        self.assertEqual(messages.detect({"LANG": "pl_PL.UTF-8"}), "pl")
        self.assertEqual(messages.detect({"LANG": "pl_PL.UTF-8", "LC_ALL": "C"}), "en")
        self.assertEqual(messages.detect({"LANG": "pl_PL.UTF-8", "LC_MESSAGES": "en_US.UTF-8"}), "en")
        self.assertEqual(messages.detect({"LANG": "en_US.UTF-8", "LANGUAGE": "pl:en"}), "pl")
        self.assertEqual(messages.detect({"LANG": "de_DE.UTF-8"}), "en")

    def test_every_translation_keeps_its_placeholders(self):
        for english, polish in messages.PL.items():
            with self.subTest(english=english):
                self.assertEqual(english.count("{}"), polish.count("{}"))
                self.assertEqual(english.count("%("), polish.count("%("))

    def test_readme_example(self):
        code, out, err = run(
            ["github-cli", "--offline"],
            lang=POLISH,
            resolve=lambda q: ["dev-util/github-cli"],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [ebuild("2.96.0")],
            available=lambda cp: Render.GITHUB_CLI,
        )
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out,
            "\n"
            "dev-util/github-cli (amd64)\n"
            "\n"
            "  WERSJA   SLOT  STATUS    REPOZYTORIUM  INFO\n"
            "  9999     0     live      gentoo\n"
            "  2.100.0  0     testowa   gentoo\n"
            "  2.98.0   0     testowa   gentoo\n"
            "* 2.96.0   0     stabilna  gentoo        zainstalowana\n"
            "\n"
            "Zainstalowana:      2.96.0 (gentoo)\n"
            "Najnowsza stabilna: 2.96.0\n"
            "Najnowsza testowa:  2.100.0\n"
            "Status:             aktualny\n",
        )

    def test_sections_and_errors(self):
        code, out, _ = run(
            ["x/y", "--offline", "-ud"],
            lang=POLISH,
            resolve=lambda q: [q],
            detect_arch=lambda: "amd64",
            installed=lambda cp: [],
            available=lambda cp: [ebuild("1.0", "~amd64")],
            use_flags=lambda cp: UseReport(ebuild("1.0"), False, (UseFlag("doc", True), UseFlag("test", False, True))),
            dependencies=lambda cp: DepReport(ebuild("1.0"), False, (Dependency("a/b", "DR", (), ()),)),
        )
        self.assertEqual(code, 0)
        self.assertIn("Status:             niezainstalowany\n", out)
        self.assertIn("Flagi USE dla 1.0 (gentoo):\n\n    + doc\n  (-) test\n\n  + włączona   (-) zamaskowana\n", out)
        self.assertIn("  ATOM  POTRZEBNA             ZAINSTALOWANA\n  a/b   budowanie, działanie  niezainstalowany\n", out)

        code, _, err = run(["nosuch", "--offline"], lang=POLISH, resolve=lambda q: [], detect_arch=lambda: "amd64")
        self.assertEqual((code, err), (1, "błąd: nie znaleziono pakietu 'nosuch'\n"))
        with mock.patch.object(messages, "LANG", "pl"), redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as caught:
                cli.parse_args(["--list-repos", "-u"])
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("użycie: eb", err.getvalue())
        self.assertIn("błąd: --list-repos nie przyjmuje pakietu, -u, -d, -m ani -l", err.getvalue())


if __name__ == "__main__":
    unittest.main()
