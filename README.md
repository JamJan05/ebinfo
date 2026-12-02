# ebinfo

*English | [Polski](README.pl.md)*

`eb` is a small command-line tool for Gentoo Linux. For a given package it shows, in one place:

- every available ebuild version from all configured repositories,
- the status of each version for your architecture: `stable`, `testing`, `live` or `unsupported`,
- the installed versions and the repository they came from,
- the latest stable and testing version,
- a summary: whether you are up to date and what you can update to,
- with `-u`, the USE flags: how Portage would build the package now, with descriptions and a comparison against the installed build,
- with `-d`, the dependencies: for the current USE flags, with what is installed for each of them,
- with `-m`, the masks and keywords: why Portage sees a version or not, and what unblocked it,
- with `-l`, the licences of every version: whether `ACCEPT_LICENSE` accepts them, which groups they belong to and where their text is.

The program prints its result and exits. There is no TUI, GUI or interactive menu. Messages are in Polish when the system language is Polish (`LANG=pl_PL.UTF-8`) and in English in every other case; `LC_ALL=C eb ...` forces English.

## Example

```text
$ eb github-cli

dev-util/github-cli (amd64)

  VERSION  SLOT  STATUS   REPOSITORY  INFO
  9999     0     live     gentoo
  2.100.0  0     testing  gentoo
  2.98.0   0     testing  gentoo
* 2.96.0   0     stable   gentoo      installed

Installed:      2.96.0 (gentoo)
Latest stable:  2.96.0
Latest testing: 2.100.0
Status:         up to date
```

In a terminal the statuses, the installed versions (`*`) and the summary are also coloured.

### USE flags

```text
$ eb dev-lang/python -u --offline
...
USE flags of 3.14.7 (gentoo):

    + ensurepip         Install the ensurepip module that uses bundled wheels to
                        bootstrap pip and setuptools
    + gdbm              Add support for sys-libs/gdbm (GNU database libraries)
    + ssl               Add support for SSL/TLS connections
    - bluetooth         Build Bluetooth protocol support in socket module
  (-) jit               Enable experimental Just-In-Time compilation support.
    - tk*               Add support for Tk GUI toolkit

  LLVM_SLOT
    + 19                Use LLVM 19.

  + enabled   - disabled   (-) masked   * differs from the installed build
```

Enabled flags are red and disabled ones blue, as in `emerge -pv`. `(+)` and `(-)` are flags forced or masked by the profile, and `*` marks a flag set differently than in the installed build. The descriptions come from the package's `metadata.xml` and from the repositories' `profiles/`.

### Masks and keywords

```text
$ eb media-libs/gexiv2 -m --offline
...
Masks and keywords of media-libs/gexiv2 (ACCEPT_KEYWORDS: amd64):

  VERSION  REPOSITORY  KEYWORDS                    VISIBLE  NOTE
  0.16.2   gentoo      ~alpha ~amd64 ~arm ~arm64   no       masked in gentoo::profiles/package.mask; testing keyword ~amd64
    # Lukas Schmelting <lschmelting@posteo.com> (2026-09-06)
    # Most revdeps still need gexiv2-0.16 compatibility fixes
    # See: https://bugs.gentoo.org/982084
  0.14.7   gentoo      ~alpha amd64 arm arm64      yes
```

`VISIBLE` says whether `emerge` considers the version at all. `NOTE` gives what holds it back (a testing keyword, a missing keyword, `package.mask` with its comment, a licence) or what let it through (`package.accept_keywords`, `package.unmask`). The keyword of your architecture is coloured: stable green, testing yellow, excluded red.

### Licences

```text
$ eb obsidian-bin -l --offline
...
Licenses of app-office/obsidian-bin (ACCEPT_LICENSE: @FREE):

  VERSION  REPOSITORY    LICENSE        ACCEPTED  NOTE
  1.13.7   overlay-nuda  Obsidian-EULA  yes       Obsidian-EULA accepted in package.license
  1.13.6   overlay-nuda  Obsidian-EULA  no        Obsidian-EULA not accepted

  LICENSE        GROUPS  FILE
  Obsidian-EULA  (none)  /var/db/repos/overlay-nuda/licenses/Obsidian-EULA
```

`LICENSE` is the ebuild's licence string with the USE conditionals resolved, and `ACCEPTED` says whether `ACCEPT_LICENSE` and `package.license` accept it. The second table lists each licence with its groups from `license_groups` and the path to its text.

### Dependencies

```text
$ eb dev-lang/python -d --offline
...
Dependencies of 3.14.7 (gentoo):

  ATOM                                 NEEDED      INSTALLED
  app-arch/bzip2:=                     build, run  1.0.8-r5
  any of:
    >=dev-build/autoconf-2.73:2.73     build       2.72-r7 (does not match)
    >=dev-build/autoconf-2.72-r1:2.72  build       2.72-r7
  dev-libs/libffi:=                    build, run  3.5.2
  dev-python/ensurepip-pip             run         not installed
  virtual/pkgconfig                    build       3
  !<sys-apps/shadow-4.7-r2             blocker     none
```

Dependencies are computed for the USE flags in effect now, so `flag? ( ... )` conditionals are already resolved. `NEEDED` says what the dependency is needed for: to build, to run or during installation. `INSTALLED` says whether the dependency is satisfied: the installed version (cyan), a version that does not match the atom (yellow), or `not installed` (red).

## Usage

```bash
eb github-cli                      # just the package name
eb dev-util/github-cli             # full atom
eb -s github-cli                   # the same; -s/--search does nothing, kept for compatibility
eb github-cli -u                   # also the USE flags
eb github-cli -d                   # also the dependencies
eb github-cli -m                   # also the masks and keywords of every version
eb github-cli -l                   # also the licences of every version
eb github-cli -udml                # everything at once (letters in any order)
LC_ALL=C eb github-cli             # in English even on a Polish system
eb github-cli --arch arm64         # statuses for another architecture
eb github-cli --all-repos          # also overlays you have not configured
eb github-cli --offline            # no network, only the local Portage tree
eb --list-repos                    # repositories visible to Portage
```

Exit codes: `0` success, `1` error, `2` ambiguous package name, `130` interrupted with Ctrl+C.

## Where the data comes from

The main source is the local Portage tree, that is every repository from `/etc/portage/repos.conf`: `gentoo`, overlays added with `eselect repository` and your own local overlays. The data is as fresh as your last `emerge --sync`.

The supplementary source is the [ebuilds.info](https://ebuilds.info/) API. It shows versions that appeared in a repository after your last sync (`not synced`) and, with `--all-repos`, versions from overlays you have not configured (`not configured`). Such versions never affect `Latest stable`, `Latest testing` or the update status. The `--offline` option turns the network off entirely.

## Installation

Requirements: Gentoo with `sys-apps/portage`, Python 3.11+ and `httpx`.

On Gentoo a plain `pip install .` fails with `externally-managed-environment` (PEP 668). The `portage` module is not on PyPI and exists only in the system site-packages, so the environment `eb` runs in must be able to see the system packages:

```bash
# recommended: a dedicated venv with access to the system packages
python3 -m venv --system-site-packages ~/.venvs/eb
~/.venvs/eb/bin/pip install .
ln -s ~/.venvs/eb/bin/eb ~/.local/bin/eb

# or pipx
pipx install --system-site-packages .

# or deliberately, bypassing the PEP 668 protection
pip install --user --break-system-packages .
```

Details, verification, updating, uninstalling and name conflicts: [docs/installation.md](docs/installation.md).

## Documentation

The detailed documentation is also available in Polish (the `*.pl.md` files next to each document).

| Document | Contents |
|---|---|
| [docs/installation.md](docs/installation.md) | installing on Gentoo, PEP 668, conflicts over the `eb` name, uninstalling |
| [docs/usage.md](docs/usage.md) | options, specifying a package, output format, masks and keywords, licences, USE flags, dependencies, colours, examples |
| [docs/statuses.md](docs/statuses.md) | how a version's status and the update summary are determined |
| [docs/data-sources.md](docs/data-sources.md) | reading from Portage and the ebuilds.info API |
| [docs/errors.md](docs/errors.md) | error messages, warnings and exit codes |
| [docs/architecture.md](docs/architecture.md) | how the program is built and the design decisions |

## License

[MIT](LICENSE).
