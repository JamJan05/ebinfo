"""The language of everything eb prints: English, or Polish when the locale
says so. t(text) translates one message; the English text is the key, so a
missing translation falls back to English unchanged."""

import os

LANG = "en"  # set by cli.main() from the environment

PL = {
    # help
    "%(prog)s [options] PACKAGE\n       %(prog)s --list-repos": "%(prog)s [opcje] PAKIET\n       %(prog)s --list-repos",
    "Show which versions of a Gentoo package are available, installed and current.":
        "Pokazuje, które wersje pakietu Gentoo są dostępne, zainstalowane i aktualne.",
    "PACKAGE": "PAKIET",
    "package to look up: a name or category/name": "pakiet do sprawdzenia: nazwa albo kategoria/nazwa",
    "ignored; kept so that 'eb -s PACKAGE' still works": "bez znaczenia; zostało, żeby 'eb -s PAKIET' nadal działało",
    "also show the USE flags, as emerge would build it now": "pokaż też flagi USE, tak jak emerge zbudowałby pakiet teraz",
    "also show the dependencies, and what is installed for them": "pokaż też zależności i to, co jest dla nich zainstalowane",
    "also show why each version is visible to Portage or not: KEYWORDS, masks, what you accepted":
        "pokaż też, czemu wersja jest widoczna dla Portage albo nie: KEYWORDS, maski, co zaakceptowano",
    "also show the licences of every version and whether ACCEPT_LICENSE accepts them":
        "pokaż też licencje każdej wersji i czy ACCEPT_LICENSE je akceptuje",
    "list the repositories Portage has configured": "wypisz repozytoria skonfigurowane w Portage",
    "architecture to judge KEYWORDS for (default: ARCH from Portage)": "architektura, dla której oceniać KEYWORDS (domyślnie ARCH z Portage)",
    "also look at overlays known to ebuilds.info that are not configured here":
        "sprawdź też overlaye znane ebuilds.info, których nie masz skonfigurowanych",
    "use the local Portage tree only, no network": "tylko lokalne drzewo Portage, bez sieci",
    "examples:": "przykłady:",
    "a package name; several matches list their atoms": "nazwa pakietu; przy kilku trafieniach lista ich atomów",
    "a full category/name": "pełne kategoria/nazwa",
    "also the USE flags, as emerge would build it now": "także flagi USE, tak jak emerge zbudowałby pakiet teraz",
    "also the dependencies, and what is installed for them": "także zależności i to, co jest dla nich zainstalowane",
    "also the masks and keywords of every version": "także maski i keywordy każdej wersji",
    "also the licences of every version": "także licencje każdej wersji",
    "judge KEYWORDS for another architecture": "oceń KEYWORDS dla innej architektury",
    "also overlays not configured here (via ebuilds.info)": "także overlaye, których tu nie ma (przez ebuilds.info)",
    "the local Portage tree only, no network": "tylko lokalne drzewo Portage, bez sieci",
    # argparse's own words
    "usage: ": "użycie: ",
    "options": "opcje", "options:": "opcje:",  # with the colon before Python 3.13, without it since
    "positional arguments": "argumenty", "positional arguments:": "argumenty:",
    "show this help message and exit": "wypisz tę pomoc i zakończ",
    "show program's version number and exit": "wypisz wersję programu i zakończ",
    "unrecognized arguments: %s": "nieznane argumenty: %s",
    "expected one argument": "oczekiwano jednego argumentu",
    "argument %(argument_name)s: %(message)s": "argument %(argument_name)s: %(message)s",
    # errors and warnings
    "error:": "błąd:",
    "warning:": "ostrzeżenie:",
    "--list-repos takes no package, -u, -d, -m or -l": "--list-repos nie przyjmuje pakietu, -u, -d, -m ani -l",
    "a package is required (or --list-repos)": "podaj pakiet (albo --list-repos)",
    "--all-repos needs ebuilds.info and cannot be combined with --offline":
        "--all-repos potrzebuje ebuilds.info i nie łączy się z --offline",
    "python module 'portage' not available (are you on Gentoo?)": "brak modułu Pythona 'portage' (czy to Gentoo?)",
    "'{}' is not a package name or category/name": "'{}' nie jest nazwą pakietu ani kategoria/nazwa",
    "unknown architecture '{}'": "nieznana architektura '{}'",
    "package '{}' was not found": "nie znaleziono pakietu '{}'",
    "ebuilds.info unavailable and local Portage tree has no ebuilds for {}":
        "ebuilds.info niedostępne, a lokalne drzewo Portage nie ma ebuildów dla {}",
    "ebuilds.info unavailable, showing local Portage tree only": "ebuilds.info niedostępne, pokazuję tylko lokalne drzewo Portage",
    "Multiple packages found:": "Znaleziono kilka pakietów:",
    "Use the full package atom, for example:": "Podaj pełny atom pakietu, na przykład:",
    # the table
    "VERSION": "WERSJA", "SLOT": "SLOT", "STATUS": "STATUS", "REPOSITORY": "REPOZYTORIUM", "INFO": "INFO",
    "stable": "stabilna", "testing": "testowa", "live": "live", "unsupported": "nieobsługiwana",
    "installed": "zainstalowana",
    "installed (no longer in tree)": "zainstalowana (nie ma już w drzewie)",
    "not synced": "niezsynchronizowana",
    "not configured": "overlay nieskonfigurowany",
    # the summary
    "Installed": "Zainstalowana", "Newer upstream": "Nowsza w indeksie", "Latest stable": "Najnowsza stabilna",
    "Latest testing": "Najnowsza testowa", "Status": "Status", "Update": "Aktualizacja",
    "not installed": "niezainstalowany", "none": "brak",
    "up to date": "aktualny", "update available": "dostępna aktualizacja",
    "live ebuild installed": "zainstalowany ebuild live",
    "installed version no longer in tree": "zainstalowanej wersji nie ma już w drzewie",
    "Slot {}:": "Slot {}:",
    # USE flags
    "USE flags": "Flagi USE", "USE flags of {}:": "Flagi USE dla {}:",
    "no ebuild in the local tree and not installed": "brak ebuilda w lokalnym drzewie, pakiet niezainstalowany",
    "none for {}": "brak dla {}",
    ", installed, no longer in tree": ", zainstalowana, nie ma już w drzewie",
    "+ enabled": "+ włączona", "- disabled": "- wyłączona", "(+) forced": "(+) wymuszona",
    "(-) masked": "(-) zamaskowana", "* differs from the installed build": "* inaczej niż w zainstalowanej wersji",
    # dependencies
    "Dependencies": "Zależności", "Dependencies of {}:": "Zależności dla {}:",
    "cannot be parsed for {}": "nie da się odczytać dla {}",
    "ATOM": "ATOM", "NEEDED": "POTRZEBNA", "INSTALLED": "ZAINSTALOWANA",
    "build": "budowanie", "run": "działanie", "install": "instalacja", "blocker": "bloker",
    "any of:": "jedna z:",
    " (does not match)": " (nie pasuje)", " (blocked)": " (blokowana)",
    # masks and keywords
    "Masks": "Maski",
    "Masks and keywords of {} (ACCEPT_KEYWORDS: {}):": "Maski i keywordy dla {} (ACCEPT_KEYWORDS: {}):",
    "no ebuild in the local tree": "brak ebuilda w lokalnym drzewie",
    "KEYWORDS": "KEYWORDS", "VISIBLE": "WIDOCZNA", "NOTE": "UWAGI",
    "yes": "tak", "no": "nie", "(none)": "(brak)",
    "no keyword for {}": "brak keyworda dla {}",
    "testing keyword {}": "keyword testowy {}",
    "keyword {}": "keyword {}",
    "masked in {}": "zamaskowana w {}",
    "license {} not accepted": "licencja {} nieakceptowana",
    "EAPI {} not supported": "EAPI {} nieobsługiwane",
    "{} accepted in package.accept_keywords": "{} zaakceptowany w package.accept_keywords",
    "unmasked in package.unmask": "odmaskowana w package.unmask",
    # licences
    "Licenses": "Licencje",
    "Licenses of {} (ACCEPT_LICENSE: {}):": "Licencje dla {} (ACCEPT_LICENSE: {}):",
    "LICENSE": "LICENCJA", "ACCEPTED": "AKCEPTOWANA", "GROUPS": "GRUPY", "FILE": "PLIK",
    "{} not accepted": "{} nieakceptowana",
    "{} accepted in package.license": "{} zaakceptowana w package.license",
    "(no file)": "(brak pliku)",
    # --list-repos
    "NAME": "NAZWA", "PATH": "ŚCIEŻKA",
}

TABLES = {"en": {}, "pl": PL}


def detect(environ=None):
    """The language the locale asks for: the first of LANGUAGE, LC_ALL,
    LC_MESSAGES and LANG that is set decides, as with gettext."""
    environ = os.environ if environ is None else environ
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = environ.get(name)
        if value:
            return "pl" if value.lower().startswith("pl") else "en"
    return "en"


def t(text):
    return TABLES[LANG].get(text, text)
