"""Tests of the parts that need neither the Portage tree nor the network.

Only portage.versions (pure version arithmetic) is used, so the tests run on
any Gentoo system without reading /var/db. Run them with:

    python -m unittest
"""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from eb import cli, local
from eb.local import Ebuild


def ebuild(version, keywords="amd64", repo="gentoo", slot="0", properties=""):
    return Ebuild(version, slot, keywords, repo, properties)


def run(argv, **fakes):
    """(exit code, stdout, stderr) of cli.main with local.* replaced by FAKES."""
    out, err = io.StringIO(), io.StringIO()
    patches = [mock.patch.object(local, name, value) for name, value in fakes.items()]
    with redirect_stdout(out), redirect_stderr(err):
        for patch in patches:
            patch.start()
        try:
            code = cli.main(argv)
        finally:
            for patch in patches:
                patch.stop()
    return code, out.getvalue(), err.getvalue()


class KeywordStatus(unittest.TestCase):
    """The table in docs/statusy.md, for amd64."""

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
    """The seven variants of docs/statusy.md."""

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

    def test_errors_exit_1(self):
        for argv, text in [
            ([], "a package is required"),
            (["a", "-s", "b"], "given twice"),
            (["--list-repos", "a"], "takes no package"),
            (["a", "--offline", "--all-repos"], "cannot be combined"),
            (["--bogus"], "unrecognized"),
        ]:
            with self.subTest(argv=argv):
                _, (code, err) = self.parse(argv)
                self.assertEqual(code, 1)
                self.assertIn(text, err)
                self.assertIn("usage: eb", err)


if __name__ == "__main__":
    unittest.main()
