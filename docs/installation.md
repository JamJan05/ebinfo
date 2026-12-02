# Installation

*English | [Polski](installation.pl.md)*

## Requirements

- **Gentoo Linux** with `sys-apps/portage` installed.
- **Python 3.11 or newer**, the same interpreter the `portage` module is installed for.
- **`httpx`:** pip installs it together with `eb`, or you can use the system `dev-python/httpx`.
- **Network access:** optional, needed only for ebuilds.info.

Before you start, check that the `portage` module is available:

```bash
python3 -c 'import portage; print(portage.VERSION)'
```

## Why not a plain `pip install .`

- **PEP 668:** Gentoo marks the system Python as "externally managed", so `pip install .` fails with `externally-managed-environment`. That is intended, because system packages are managed by Portage, not pip.
- **No `portage` on PyPI:** the module exists only in the system site-packages, for example `/usr/lib/python3.14/site-packages/portage`. So it cannot be added to the dependencies in `pyproject.toml`, and an ordinary venv does not see it.

Every way of installing therefore has to provide access to the system packages.

## Method 1: a venv with access to the system packages (recommended)

```bash
git clone git@github.com:JamJan05/ebinfo.git
cd ebinfo
python3 -m venv --system-site-packages ~/.venvs/eb
~/.venvs/eb/bin/pip install .
mkdir -p ~/.local/bin
ln -s ~/.venvs/eb/bin/eb ~/.local/bin/eb
```

`~/.local/bin` has to be in `PATH`. In fish:

```fish
fish_add_path ~/.local/bin
```

This method is recommended because it needs nothing from outside `::gentoo`. `pipx` is available neither in `::gentoo` nor in `::guru` (checked 2026-09-10; ebuilds.info knows `dev-python/pipx` only from the `amedeos` overlay).

If `dev-python/httpx` is installed system-wide, pip detects it thanks to `--system-site-packages` and does not download a second copy.

## Method 2: pipx

```bash
pipx install --system-site-packages .
```

`pipx` creates the venv and the link to the command in `~/.local/bin` by itself. You first have to get it from outside `::gentoo`, though.

## Method 3: `pip --user`, bypassing PEP 668 (deliberately)

```bash
pip install --user --break-system-packages .
```

The packages end up in `~/.local/lib/python3.X/site-packages`, which Portage does not track. A copy of `httpx` and its dependencies in that directory can shadow the system versions in every Python program run by your user. To avoid that, install the dependencies from Portage and skip them in pip:

```bash
sudo emerge --ask dev-python/httpx
pip install --user --break-system-packages --no-deps .
```

## Verifying the installation

```bash
eb --version
eb --list-repos
eb sys-apps/portage --offline
```

If you get `error: python module 'portage' not available (are you on Gentoo?)`, the venv was created without `--system-site-packages` or with a different interpreter than the one `portage` is installed for. Create the venv again.

## Updating

```bash
cd ebinfo
git pull
~/.venvs/eb/bin/pip install --force-reinstall --no-deps .
```

For pipx: `pipx reinstall ebinfo`.

## Uninstalling

| Installation method | Command |
|---|---|
| venv | `rm -rf ~/.venvs/eb ~/.local/bin/eb` |
| pipx | `pipx uninstall ebinfo` |
| `pip --user` | `pip uninstall --break-system-packages ebinfo` |

The Python package is called `ebinfo`, and the command is `eb`.

## Conflicts over the `eb` name

Before the command name was chosen, it was checked whether `eb` collides with an existing command on Gentoo (2026-09-10):

- **This system:** there is no `eb` command in `PATH`.
- **`dev-libs/eb` from `::gentoo`** (EB Library, a library for books on CD-ROM) installs `ebzip`, `ebstopcode`, `ebinfo`, `ebappendix`, `ebrefile` and `ebfont`. This was checked in the `Makefile.am` files of the `eb-4.4.3` sources. There is no `eb` among them. The package does have an `ebinfo` command, but here that is only the name of the repository and of the Python package, and `eb` installs no such command. There is no conflict.
- **EasyBuild** (`sys-cluster/easybuild` from the `science` overlay, absent from `::gentoo`) installs an `eb` command. A conflict occurs only when both programs are installed: the one whose directory comes first in `PATH` runs. The workaround is an alias or calling the full path `~/.venvs/eb/bin/eb`.

The conflict with EasyBuild affects only an unusual setup and does not stop the program from working, so the `eb` name stays.
