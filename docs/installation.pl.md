# Instalacja

*[English](installation.md) | Polski*

## Wymagania

- **Gentoo Linux** z zainstalowanym `sys-apps/portage`.
- **Python 3.11 lub nowszy**, ten sam interpreter, dla którego jest zainstalowany moduł `portage`.
- **`httpx`:** instaluje go pip razem z `eb` albo można użyć systemowego `dev-python/httpx`.
- **Dostęp do sieci:** opcjonalny, potrzebny tylko do ebuilds.info.

Zanim zaczniesz, sprawdź, czy moduł `portage` jest dostępny:

```bash
python3 -c 'import portage; print(portage.VERSION)'
```

## Dlaczego nie zwykłe `pip install .`

- **PEP 668:** Gentoo oznacza systemowego Pythona jako „externally managed”, więc `pip install .` kończy się błędem `externally-managed-environment`. Tak ma być, bo pakietami systemowymi zarządza Portage, nie pip.
- **Brak `portage` na PyPI:** moduł istnieje tylko w systemowym site-packages, na przykład `/usr/lib/python3.14/site-packages/portage`. Nie da się go więc dodać do zależności w `pyproject.toml`, a zwykły venv go nie widzi.

Każdy sposób instalacji musi więc zapewnić dostęp do pakietów systemowych.

## Sposób 1: venv z dostępem do pakietów systemowych (zalecany)

```bash
git clone git@github.com:JamJan05/ebinfo.git
cd ebinfo
python3 -m venv --system-site-packages ~/.venvs/eb
~/.venvs/eb/bin/pip install .
mkdir -p ~/.local/bin
ln -s ~/.venvs/eb/bin/eb ~/.local/bin/eb
```

`~/.local/bin` musi być w `PATH`. W fish:

```fish
fish_add_path ~/.local/bin
```

Ten sposób jest zalecany, bo nie wymaga niczego spoza `::gentoo`. `pipx` nie jest dostępny ani w `::gentoo`, ani w `::guru` (sprawdzone 2026-09-10; ebuilds.info zna `dev-python/pipx` tylko z overlaya `amedeos`).

Jeśli `dev-python/httpx` jest zainstalowany systemowo, pip wykryje go dzięki `--system-site-packages` i nie pobierze drugiej kopii.

## Sposób 2: pipx

```bash
pipx install --system-site-packages .
```

`pipx` sam tworzy venv i link do komendy w `~/.local/bin`. Musisz go jednak najpierw zdobyć spoza `::gentoo`.

## Sposób 3: `pip --user` z pominięciem PEP 668 (świadomie)

```bash
pip install --user --break-system-packages .
```

Pakiety trafiają do `~/.local/lib/python3.X/site-packages`, którego Portage nie śledzi. Kopia `httpx` i jego zależności w tym katalogu może przesłonić wersje systemowe w każdym programie w Pythonie uruchamianym przez twojego użytkownika. Żeby tego uniknąć, zainstaluj zależności z Portage i pomiń je w pip:

```bash
sudo emerge --ask dev-python/httpx
pip install --user --break-system-packages --no-deps .
```

## Sprawdzenie instalacji

```bash
eb --version
eb --list-repos
eb sys-apps/portage --offline
```

Jeśli pojawi się `error: python module 'portage' not available (are you on Gentoo?)`, venv został utworzony bez `--system-site-packages` albo innym interpreterem niż ten, dla którego jest zainstalowany `portage`. Utwórz venv jeszcze raz.

## Aktualizacja

```bash
cd ebinfo
git pull
~/.venvs/eb/bin/pip install --force-reinstall --no-deps .
```

Dla pipx: `pipx reinstall ebinfo`.

## Odinstalowanie

| Sposób instalacji | Polecenie |
|---|---|
| venv | `rm -rf ~/.venvs/eb ~/.local/bin/eb` |
| pipx | `pipx uninstall ebinfo` |
| `pip --user` | `pip uninstall --break-system-packages ebinfo` |

Pakiet Pythona nazywa się `ebinfo`, a komenda `eb`.

## Konflikty nazwy `eb`

Przed wyborem nazwy komendy sprawdzono, czy `eb` nie koliduje z istniejącym poleceniem na Gentoo (2026-09-10):

- **Ten system:** w `PATH` nie ma polecenia `eb`.
- **`dev-libs/eb` z `::gentoo`** (EB Library, biblioteka do książek na CD-ROM) instaluje `ebzip`, `ebstopcode`, `ebinfo`, `ebappendix`, `ebrefile` i `ebfont`. Sprawdzono to w plikach `Makefile.am` w źródłach `eb-4.4.3`. Wśród nich nie ma `eb`. Pakiet ma komendę `ebinfo`, ale to u nas tylko nazwa repozytorium i pakietu Pythona, a `eb` takiej komendy nie instaluje. Konfliktu nie ma.
- **EasyBuild** (`sys-cluster/easybuild` z overlaya `science`, nieobecnego w `::gentoo`) instaluje komendę `eb`. Konflikt wystąpi tylko wtedy, gdy oba programy są zainstalowane: uruchomi się ten, którego katalog jest wcześniej w `PATH`. Obejście to alias albo wywołanie pełnej ścieżki `~/.venvs/eb/bin/eb`.

Konflikt z EasyBuild dotyczy tylko nietypowej konfiguracji i nie uniemożliwia działania, więc nazwa `eb` zostaje.
