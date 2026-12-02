# Źródła danych

*[English](data-sources.md) | Polski*

## Przegląd

| Dane | Źródło | Sieć |
|---|---|---|
| zainstalowane wersje | Portage: `vartree` (`/var/db/pkg`) | nie |
| nazwa pakietu na atom | Portage: `porttree` i `vartree` | nie; z `--all-repos` wyszukiwanie w ebuilds.info, gdy lokalnie nic nie pasuje |
| dostępne ebuildy | Portage: `porttree`, wszystkie repozytoria z `/etc/portage/repos.conf` | nie |
| architektura | `portage.settings["ARCH"]` albo `--arch` | nie |
| wersje nowsze niż lokalny sync, overlaye nieskonfigurowane | API ebuilds.info | tak (nigdy z `--offline`) |

Lokalne drzewo jest tak aktualne jak ostatni `emerge --sync` albo `emaint sync`. Repozytorium bez synchronizacji, np. lokalny overlay z `eselect repository create`, jest aktualne w chwili zapisu plików na dysku.

## Portage

`eb` używa systemowego modułu Pythona `portage`. Nie wymaga gentoolkit ani uruchamiania `emerge`, `equery` czy `portageq`.

```python
import portage

arch = portage.settings["ARCH"]
porttree = portage.db[portage.root]["porttree"].dbapi   # ebuildy w repozytoriach
vartree = portage.db[portage.root]["vartree"].dbapi     # zainstalowane pakiety
```

### Zainstalowane wersje

```python
for cpv in vartree.match("dev-util/github-cli"):
    repo, keywords, slot, properties = vartree.aux_get(
        cpv, ["repository", "KEYWORDS", "SLOT", "PROPERTIES"]
    )
```

- **`repository`** to repozytorium, z którego pakiet zainstalowano.
- **`KEYWORDS`** są takie, jakie były w chwili instalacji.
- **`SLOT`** zawiera subslot, np. `0/3` dla `dev-libs/openssl`. `eb` go odcina.

### Dostępne ebuildy

```python
for cpv in porttree.cp_list("dev-util/github-cli"):
    keywords, slot, properties = porttree.aux_get(
        cpv, ["KEYWORDS", "SLOT", "PROPERTIES"], myrepo=cpv.repo
    )
```

- **`cp_list` zamiast `match`:** `porttree.match(cp)` zwraca tylko wersje widoczne przy bieżących `ACCEPT_KEYWORDS` i maskach. Na systemie, na którym to sprawdzono, `match("dev-util/github-cli")` zwrócił samo `2.96.0`, a `cp_list` zwrócił `2.96.0`, `2.98.0`, `2.100.0` i `9999`.
- **Kilka repozytoriów:** `cp_list` zwraca ebuildy ze wszystkich repozytoriów, a tę samą wersję z dwóch repozytoriów dwa razy. Każdy wpis ma atrybut `repo` z nazwą repozytorium.
- **`aux_get` z `myrepo`:** czyta metadane z właściwego repozytorium, gdy wersja jest w kilku.
- **Uszkodzone metadane:** ebuild, dla którego nie da się ich wygenerować, powoduje `KeyError` (`portage.exception.PortageKeyError`). Taki ebuild jest pomijany.
- **Brak pamięci podręcznej metadanych:** w repozytorium bez `metadata/md5-cache` (np. lokalny overlay) `aux_get` generuje metadane, uruchamiając ebuild. To wolniejsze, ale działa.

### Nazwa pakietu na atom

- **Pełny atom:** `porttree.cp_list(atom)` albo `vartree.cp_list(atom)` sprawdza, czy pakiet istnieje w drzewie albo jest zainstalowany.
- **Sama nazwa:** lista wszystkich atomów z `porttree.cp_all()` i `vartree.cp_all()`, z których wybierane są te o dokładnie tej nazwie. W sprawdzanej konfiguracji z pięcioma repozytoriami `cp_all()` zwrócił około 21,7 tys. pakietów.

`portage.dep_expand` się tu nie nadaje, bo przy niejednoznacznej nazwie po cichu wybiera jeden atom. Dla `1password` zwrócił `gui-apps/1password`, pomijając `acct-group/1password`.

### Repozytoria i architektury

- **Repozytoria:** `porttree.repositories` daje obiekty z polami `name` i `location`. Z nich korzysta `eb --list-repos`.
- **Architektury:** lista znanych architektur do sprawdzania `--arch` to plik `profiles/arch.list` w repozytorium `gentoo` (ścieżka z `porttree.getRepositoryPath("gentoo")`).

### Flagi USE (`-u`) i zależności (`-d`)

Obie opcje opisują ten sam ebuild, wybrany tak samo:

- **Ebuild:** `porttree.xmatch("bestmatch-visible", atom)`, czyli ten, który wybrałby `emerge`. Gdy nic nie jest widoczne, ostatni z `cp_list()`. Gdy drzewo nie ma żadnego ebuilda, ostatni z `vartree.match(atom)`.
- **Lista flag:** `IUSE` z `aux_get()`, bez przedrostków `+` i `-` (to tylko domyślne wartości ebuilda).
- **Stan:** kopia konfiguracji `portage.config(clone=portage.settings)` po `setcpv(cpv, mydb=porttree)`; `PORTAGE_USE` to flagi włączone, a `useforce` i `usemask` to flagi wymuszone i zamaskowane dla tego ebuilda. Dla wersji zainstalowanej bez ebuilda stan pochodzi z `USE` zapisanego w `/var/db/pkg`.
- **Porównanie z instalacją:** `USE` i `IUSE` zainstalowanej wersji z tego samego slotu (`vartree.aux_get()`).
- **Grupy:** `USE_EXPAND` i `USE_EXPAND_HIDDEN` z `portage.settings`; flaga należy do grupy o najdłuższym pasującym przedrostku.
- **Opisy:** `portage.xml.metadata.MetaDataXML` dla `metadata.xml` z katalogu ebuilda (`porttree.findname()`), a potem pliki `profiles/desc/GRUPA.desc` i `profiles/use.desc` z każdego repozytorium, w formacie `klucz - opis`.

Zależności (`-d`):

- **Zapis:** `BDEPEND`, `DEPEND`, `RDEPEND`, `PDEPEND`, `IDEPEND` i `EAPI` z `aux_get()` tego samego ebuilda (albo z `/var/db/pkg` dla wersji bez ebuilda).
- **Redukcja:** `portage.dep.use_reduce(zapis, uselist=flagi, eapi=..., opconvert=True, token_class=Atom)` rozwija warunki `flaga? ( ... )` według flag USE z punktu wyżej i zostawia grupy `||` jako listy zaczynające się od `"||"`. `Atom.evaluate_conditionals(flagi)` zamienia potem `[ssl?]` na `[ssl]`. Błędny zapis (`InvalidDependString`) kończy się komunikatem `cannot be parsed`.
- **Co zainstalowane:** `vartree.match(atom)` (bez `!` blokera) daje wersje spełniające atom, a `vartree.match(kategoria/nazwa)` wszystkie zainstalowane wersje pakietu; różnica między nimi to `(does not match)`.

Maski i keywordy (`-m`):

- **Werdykt:** `portage.package.ebuild.getmaskingstatus._getmaskingstatus(cpv, settings, porttree, myrepo)` zwraca listę powodów, dla których ebuild jest niewidoczny (pusta lista to wersja widoczna). Każdy powód ma kategorię: `KEYWORDS` z komunikatem `~amd64 keyword`, `-amd64 keyword` albo `missing keyword`; `package.mask` albo `profile`; `LICENSE`; `EAPI`; inne rzadkie. Uwzględnia całą konfigurację użytkownika, tak jak `emerge`.
- **Komentarz maski:** `getmaskingreason(cpv, settings=, portdb=, return_location=True, myrepo=)` daje tekst komentarza nad wpisem w `package.mask` i ścieżkę pliku; ścieżka w repozytorium jest skracana do `nazwa::profiles/package.mask`.
- **Co odblokowano:** `settings._keywords_manager.getPKeywords(cpv, slot, repo, ACCEPT_KEYWORDS)` to keywordy przyjęte dla tej wersji w `package.accept_keywords`; `settings._mask_manager.getRawMaskAtom(cpv, slot, repo)` mówi, czy wersja jest w `package.mask` z pominięciem `package.unmask`, więc maska bez powodu w werdykcie oznacza odmaskowanie.

Licencje (`-l`):

- **Zapis:** `LICENSE` z `aux_get()`, zredukowany przez `use_reduce` do flag USE tej wersji (`setcpv()` na jednej kopii konfiguracji dla wszystkich wersji).
- **Ocena:** `settings._license_manager.getMissingLicenses(cpv, use, license, slot, repo)`, ta sama funkcja, którą `emerge` maskuje pakiet przez licencję. `_getPkgAcceptLicense(cpv, slot, repo)` zwraca `ACCEPT_LICENSE` powiększone o wpisy z `package.license` dla tej wersji; nadwyżka ponad globalną listę to to, co użytkownik dopisał.
- **Grupy:** `settings._license_manager._license_groups`, czyli `profiles/license_groups` ze wszystkich repozytoriów; wypisywane są grupy, w których nazwa licencji występuje bezpośrednio.
- **Plik:** `licenses/NAZWA` w repozytorium ebuilda (`porttree.getRepositoryPath()`), a gdy go tam nie ma, w kolejnych skonfigurowanych repozytoriach.
- **`ACCEPT_LICENSE` w nagłówku** jest czytane przed pierwszym `setcpv()`, bo po nim Portage zawęża tę zmienną do licencji pakietu.

ebuilds.info ma własne endpointy flag USE i zależności (tabela niżej), ale `eb` z nich nie korzysta: stan flagi i spełnienie zależności zależą od lokalnej konfiguracji, którą zna tylko Portage.

## ebuilds.info

[ebuilds.info](https://ebuilds.info/) to indeks ebuildów z repozytorium `gentoo` i kilkuset overlayów. Na 2026-09-10 lista `/api/v1/overlays` liczyła 457 pozycji. API nie wymaga uwierzytelniania.

### Dokumentacja API

Dokumentacja jest pod adresem <https://ebuilds.info/docs>. To aplikacja w JavaScripcie (Angular), więc zwykłe pobranie strony zwraca pusty szkielet HTML. Treść dokumentacji jest w jednym z plików JS aplikacji i stamtąd została odczytana 2026-09-10. Wszystkie endpointy to `GET`:

| Grupa | Endpoint | Opis z dokumentacji |
|---|---|---|
| Search | `/api/v1/search` | wyszukiwanie pełnotekstowe; parametry `q`, `category`, `overlay`, `arch`, `maintainer`, `limit` (domyślnie 50, maks. 250), `offset` |
| Packages | `/api/v1/packages/{category}/{name}` | szczegóły pakietu ze wszystkimi ebuildami; domyślnie repozytorium główne, parametr `overlay` wybiera overlay |
| | `/api/v1/packages/category/{category}` | pakiety w kategorii |
| | `/api/v1/packages/categories` | kategorie z liczbą pakietów |
| | `/api/v1/packages/latest` | ostatnio dodane ebuildy |
| | `/api/v1/packages/{category}/{name}/upstream` | informacje o wersji upstream |
| | `/api/v1/packages/{category}/{name}/deps` | graf zależności; `ebuild_id`, `depth` (1-4) |
| USE Flags | `/api/v1/packages/useflags` | flagi USE z liczbą użyć i opisami |
| | `/api/v1/packages/useflag/{flag}` | pakiety używające flagi |
| Overlays | `/api/v1/overlays` | wszystkie overlaye ze statystykami |
| | `/api/v1/overlays/{name}` | szczegóły overlaya |
| | `/api/v1/overlays/{name}/packages` | pakiety w overlayu |
| Dependency Graph | `/api/v2/graph/{category}/{name}` | gotowy graf zależności; `dir` = `fwd` albo `rev` |
| News & Security | `/api/v1/news`, `/api/v1/news/{slug}` | wiadomości projektu Gentoo |
| | `/api/v1/glsa` | Gentoo Linux Security Advisories; `limit`, `offset` |
| | `/api/v1/portage-news`, `/api/v1/portage-news/{itemId}`, `/api/v1/portage-news/package/{category}/{name}` | wiadomości Portage (GLEP 42) |
| Stats | `/api/v1/stats` | statystyki globalne |
| Feeds | `/feed.xml`, `/sitemap.xml` | RSS i sitemap |

**Limit zapytań:** według dokumentacji 60 na minutę z jednego adresu IP, a odpowiedzi mają zawierać standardowe nagłówki limitu. W odpowiedziach sprawdzonych 2026-09-10 takich nagłówków nie było.

`eb` używa tylko dwóch endpointów: `/api/v1/packages/{category}/{name}` i `/api/v1/search`.

### Format odpowiedzi

Dokumentacja nie opisuje struktury odpowiedzi. Poniższe pola pochodzą z prawdziwych odpowiedzi z 2026-09-10.

`GET /api/v1/packages/dev-util/github-cli` (skrócone):

```json
{
  "id": 21243,
  "category": "dev-util",
  "name": "github-cli",
  "overlay": "gentoo",
  "description": "GitHub CLI",
  "homepage": "cli/cli",
  "maintainerName": "William Hubbs",
  "maintainerEmail": "williamh@gentoo.org",
  "ebuilds": [
    {
      "id": 32671,
      "version": "9999",
      "slot": "0",
      "keywords": null,
      "license": "MIT",
      "eapi": 9,
      "rdepend": ">=dev-vcs/git-1.7.3",
      "bdepend": ">=dev-lang/go-1.26.1",
      "srcUri": "https://github.com/cli/cli/archive/v${PV}.tar.gz -> ${P}.tar.gz",
      "firstSeen": "2026-07-09T00:04:36.093263Z",
      "gitCreatedAt": "2020-05-18T15:47:09Z",
      "historic": false
    },
    {
      "version": "2.92.0",
      "slot": "0",
      "keywords": "amd64 arm64 ~loong ppc64 ~riscv",
      "historic": true
    }
  ],
  "hasFiles": true,
  "useFlagDescriptions": null,
  "otherOverlays": null
}
```

Pola, z których korzysta `eb`:

| Pole | Typ | Uwagi |
|---|---|---|
| `overlay` | tekst | overlay, którego dotyczy odpowiedź |
| `ebuilds[].version` | tekst | wersja z rewizją, jak w nazwie pliku ebuilda (`0-r2`) |
| `ebuilds[].slot` | tekst | slot |
| `ebuilds[].keywords` | tekst albo `null` | `null` m.in. dla ebuildów live |
| `ebuilds[].historic` | wartość logiczna | `true` dla ebuildów usuniętych z repozytorium, które indeks nadal pamięta |
| `otherOverlays` | lista nazw albo `null` | inne overlaye z tym samym pakietem |

`GET /api/v1/search?q=github-cli` (skrócone):

```json
{
  "totalCount": 92,
  "results": [
    {
      "id": 21243,
      "category": "dev-util",
      "name": "github-cli",
      "overlay": "gentoo",
      "description": "GitHub CLI",
      "homepage": "cli/cli",
      "ql": 0,
      "keywords": "~amd64 ~arm64 ~loong ~ppc64 ~riscv",
      "version": "2.100.0"
    }
  ]
}
```

Wyniki zawierają jeden wiersz na parę pakiet i overlay. Wyszukiwanie jest pełnotekstowe: `q=github-cli` zwraca 92 wyniki, w tym `acct-group/github-exporter` i pakiety emacsa.

### Zaobserwowane zachowanie

- **Bez parametru `overlay`** endpoint pakietu zwraca `gentoo`, jeśli `gentoo` ma pakiet. W przeciwnym razie zwraca dowolny overlay, który go ma. Dla `dev-util/vscode-langservers-extracted` był to `bennypowers`, choć pakiet jest też w `guru`.
- **Nazwa w parametrze `overlay`** rozróżnia wielkość liter: `overlay=guru` działa, `overlay=GURU` daje 404. Niektóre overlaye mają wielkie litery w nazwie, np. `Miezhiko`.
- **Nieznany pakiet albo overlay** daje HTTP 404 z opisem błędu w JSON (RFC 9110):

  ```json
  {"type": "https://tools.ietf.org/html/rfc9110#section-15.5.5", "title": "Not Found", "status": 404, "traceId": "..."}
  ```

- **Wersje `historic`** sięgają tylko do początku indeksowania danego repozytorium (`firstSeen`). Dla `github-cli` indeks pamięta usunięte `2.92.0`, `2.93.0` i `2.94.0`, a starszych już nie.
- **Prywatne i lokalne repozytoria nie są w indeksie**, np. `overlay-nuda` i `gentstore` z sprawdzanego systemu. `gentoo`, `guru` i `hyproverlay` są.

### Jak `eb` korzysta z API

#### Tryb domyślny

Jedno zapytanie:

```text
GET /api/v1/packages/{category}/{name}?overlay=gentoo
```

Parametr `overlay=gentoo` jest podawany zawsze, bo bez niego API mogłoby zwrócić inny overlay (zob. wyżej). Ebuildy z odpowiedzi, których nie ma w lokalnym `gentoo`, dostają `INFO` = `not synced`, z dwoma wyjątkami:

- **ebuildy `historic`** są pomijane,
- **wersja starsza od najstarszej lokalnej wersji tego pakietu w `gentoo`** jest pomijana (nie dotyczy live). Indeks bywa opóźniony, a taka wersja została już najpewniej usunięta lokalnie, a nie jest nowością. Gdy lokalnie nie ma żadnej wersji z tego repozytorium, pomijane są tylko wersje `historic`.

#### Z `--all-repos`

1. `GET /api/v1/packages/{category}/{name}` bez `overlay` zwraca pierwszy overlay i listę `otherOverlays`.
2. Dla każdego overlaya z `otherOverlays` jest jeszcze jedno zapytanie z `?overlay=NAZWA`.
3. Każdy overlay jest oceniany tak:
   - **skonfigurowany lokalnie** (np. `gentoo`, `guru`): wersje, których brak lokalnie, dostają `not synced`, z tymi samymi wyjątkami co wyżej,
   - **nieskonfigurowany:** wszystkie jego wersje (bez `historic`) dostają `not configured`.

Gdy sama nazwa nie pasuje do niczego lokalnie, `eb` najpierw szuka jej przez wyszukiwarkę:

```text
GET /api/v1/search?q=NAZWA&limit=250&offset=0
```

Z wyników wybiera pakiety o dokładnie tej nazwie. Pobiera najwyżej 4 strony po 250 wyników. Kilka różnych atomów oznacza niejednoznaczną nazwę (kod `2`).

#### Zasady łączenia z danymi lokalnymi

- **Pierwszeństwo:** API nigdy nie nadpisuje danych lokalnych. Przy tej samej wersji w tym samym repozytorium wygrywa lokalne drzewo, a wiersz z API jest pomijany.
- **Aktualizacje:** `Latest stable`, `Latest testing` i podsumowanie są liczone wyłącznie z lokalnego drzewa. Wersje `not synced` i `not configured` mogą się pojawić tylko w wierszu `Newer upstream`.
- **Statusy:** wersje z API dostają status według tych samych reguł co lokalne, zob. [statuses.pl.md](statuses.pl.md).

### Liczba zapytań

| Wywołanie | Zapytania |
|---|---|
| `eb PAKIET` | 1 |
| `eb PAKIET --all-repos` | 1 + liczba overlayów w `otherOverlays` (dla `app-editors/vscode` 6) |
| `eb NAZWA --all-repos`, gdy nazwy nie ma lokalnie | do 4 zapytań `/search`, potem jak wyżej |
| `eb PAKIET --offline`, `eb --list-repos` | 0 |

### Błędy sieci

Każde zapytanie ma limit czasu 10 sekund. Każdy z problemów poniżej kończy korzystanie z API w tym uruchomieniu, a `eb` wypisuje jedno ostrzeżenie na stderr i działa dalej na danych lokalnych:

- **brak połączenia albo przekroczony czas,**
- **kod HTTP inny niż 200 i 404,** np. 429 po przekroczeniu limitu albo 500,
- **odpowiedź, która nie jest poprawnym JSON-em** albo ma nieoczekiwaną strukturę,
- **brak modułu `httpx`.**

Komunikat ostrzeżenia:

```text
warning: ebuilds.info unavailable, showing local Portage tree only
```

Odpowiedź 404 nie jest błędem. Oznacza, że dany overlay nie ma tego pakietu. Z `--offline` `eb` nie łączy się z siecią i nawet nie importuje `httpx`.
