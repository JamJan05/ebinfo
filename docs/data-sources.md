# Data sources

*English | [Polski](data-sources.pl.md)*

## Overview

| Data | Source | Network |
|---|---|---|
| installed versions | Portage: `vartree` (`/var/db/pkg`) | no |
| package name to atom | Portage: `porttree` and `vartree` | no; with `--all-repos` a search in ebuilds.info when nothing matches locally |
| available ebuilds | Portage: `porttree`, all repositories from `/etc/portage/repos.conf` | no |
| architecture | `portage.settings["ARCH"]` or `--arch` | no |
| versions newer than the local sync, overlays that are not configured | the ebuilds.info API | yes (never with `--offline`) |

The local tree is as current as the last `emerge --sync` or `emaint sync`. A repository without syncing, e.g. a local overlay made with `eselect repository create`, is as current as the files on disk.

## Portage

`eb` uses the system `portage` Python module. It needs neither gentoolkit nor running `emerge`, `equery` or `portageq`.

```python
import portage

arch = portage.settings["ARCH"]
porttree = portage.db[portage.root]["porttree"].dbapi   # ebuilds in the repositories
vartree = portage.db[portage.root]["vartree"].dbapi     # installed packages
```

### Installed versions

```python
for cpv in vartree.match("dev-util/github-cli"):
    repo, keywords, slot, properties = vartree.aux_get(
        cpv, ["repository", "KEYWORDS", "SLOT", "PROPERTIES"]
    )
```

- **`repository`** is the repository the package was installed from.
- **`KEYWORDS`** are as they were at the moment of installation.
- **`SLOT`** contains the subslot, e.g. `0/3` for `dev-libs/openssl`. `eb` cuts it off.

### Available ebuilds

```python
for cpv in porttree.cp_list("dev-util/github-cli"):
    keywords, slot, properties = porttree.aux_get(
        cpv, ["KEYWORDS", "SLOT", "PROPERTIES"], myrepo=cpv.repo
    )
```

- **`cp_list` instead of `match`:** `porttree.match(cp)` returns only the versions visible under the current `ACCEPT_KEYWORDS` and masks. On the system where this was checked, `match("dev-util/github-cli")` returned just `2.96.0`, while `cp_list` returned `2.96.0`, `2.98.0`, `2.100.0` and `9999`.
- **Several repositories:** `cp_list` returns ebuilds from all repositories, and the same version from two repositories twice. Each entry has a `repo` attribute with the repository name.
- **`aux_get` with `myrepo`:** reads the metadata from the right repository when a version is in several.
- **Broken metadata:** an ebuild whose metadata cannot be generated raises `KeyError` (`portage.exception.PortageKeyError`). Such an ebuild is skipped.
- **No metadata cache:** in a repository without `metadata/md5-cache` (e.g. a local overlay) `aux_get` generates the metadata by running the ebuild. That is slower, but it works.

### Package name to atom

- **A full atom:** `porttree.cp_list(atom)` or `vartree.cp_list(atom)` checks whether the package exists in the tree or is installed.
- **A bare name:** the list of all atoms from `porttree.cp_all()` and `vartree.cp_all()`, from which those with exactly that name are picked. In the tested setup with five repositories `cp_all()` returned about 21.7 thousand packages.

`portage.dep_expand` is not suitable here, because for an ambiguous name it silently picks one atom. For `1password` it returned `gui-apps/1password`, skipping `acct-group/1password`.

### Repositories and architectures

- **Repositories:** `porttree.repositories` gives objects with `name` and `location` fields. `eb --list-repos` uses them.
- **Architectures:** the list of known architectures for checking `--arch` is the `profiles/arch.list` file in the `gentoo` repository (path from `porttree.getRepositoryPath("gentoo")`).

### USE flags (`-u`) and dependencies (`-d`)

Both options describe the same ebuild, chosen the same way:

- **Ebuild:** `porttree.xmatch("bestmatch-visible", atom)`, i.e. the one `emerge` would pick. When nothing is visible, the last one from `cp_list()`. When the tree has no ebuild at all, the last one from `vartree.match(atom)`.
- **Flag list:** `IUSE` from `aux_get()`, without the `+` and `-` prefixes (those are only the ebuild's defaults).
- **State:** a copy of the configuration, `portage.config(clone=portage.settings)`, after `setcpv(cpv, mydb=porttree)`; `PORTAGE_USE` holds the enabled flags, and `useforce` and `usemask` the flags forced and masked for this ebuild. For a version installed without an ebuild the state comes from the `USE` recorded in `/var/db/pkg`.
- **Comparison with the installation:** `USE` and `IUSE` of the installed version from the same slot (`vartree.aux_get()`).
- **Groups:** `USE_EXPAND` and `USE_EXPAND_HIDDEN` from `portage.settings`; a flag belongs to the group with the longest matching prefix.
- **Descriptions:** `portage.xml.metadata.MetaDataXML` for the `metadata.xml` in the ebuild's directory (`porttree.findname()`), and then the `profiles/desc/GROUP.desc` and `profiles/use.desc` files from every repository, in the `key - description` format.

Dependencies (`-d`):

- **String:** `BDEPEND`, `DEPEND`, `RDEPEND`, `PDEPEND`, `IDEPEND` and `EAPI` from `aux_get()` of the same ebuild (or from `/var/db/pkg` for a version without an ebuild).
- **Reduction:** `portage.dep.use_reduce(string, uselist=flags, eapi=..., opconvert=True, token_class=Atom)` expands the `flag? ( ... )` conditionals according to the USE flags from the point above and leaves `||` groups as lists starting with `"||"`. `Atom.evaluate_conditionals(flags)` then turns `[ssl?]` into `[ssl]`. An invalid string (`InvalidDependString`) ends with the `cannot be parsed` message.
- **What is installed:** `vartree.match(atom)` (without the blocker's `!`) gives the versions that satisfy the atom, and `vartree.match(category/name)` all installed versions of the package; the difference between them is `(does not match)`.

Masks and keywords (`-m`):

- **Verdict:** `portage.package.ebuild.getmaskingstatus._getmaskingstatus(cpv, settings, porttree, myrepo)` returns the list of reasons why the ebuild is not visible (an empty list means a visible version). Each reason has a category: `KEYWORDS` with the message `~amd64 keyword`, `-amd64 keyword` or `missing keyword`; `package.mask` or `profile`; `LICENSE`; `EAPI`; other rare ones. It takes the user's whole configuration into account, just like `emerge`.
- **Mask comment:** `getmaskingreason(cpv, settings=, portdb=, return_location=True, myrepo=)` gives the text of the comment above the entry in `package.mask` and the file path; a path inside a repository is shortened to `name::profiles/package.mask`.
- **What was unlocked:** `settings._keywords_manager.getPKeywords(cpv, slot, repo, ACCEPT_KEYWORDS)` is the keywords accepted for this version in `package.accept_keywords`; `settings._mask_manager.getRawMaskAtom(cpv, slot, repo)` tells whether the version is in `package.mask` regardless of `package.unmask`, so a mask with no reason in the verdict means it was unmasked.

Licences (`-l`):

- **String:** `LICENSE` from `aux_get()`, reduced by `use_reduce` to the USE flags of that version (`setcpv()` on one copy of the configuration for all versions).
- **Evaluation:** `settings._license_manager.getMissingLicenses(cpv, use, license, slot, repo)`, the same function `emerge` uses to mask a package because of its licence. `_getPkgAcceptLicense(cpv, slot, repo)` returns `ACCEPT_LICENSE` extended with the `package.license` entries for this version; whatever goes beyond the global list is what the user added.
- **Groups:** `settings._license_manager._license_groups`, i.e. `profiles/license_groups` from all repositories; the groups printed are those in which the licence name appears directly.
- **File:** `licenses/NAME` in the ebuild's repository (`porttree.getRepositoryPath()`), and if it is not there, in the other configured repositories in turn.
- **`ACCEPT_LICENSE` in the header** is read before the first `setcpv()`, because after it Portage narrows this variable down to the package's licences.

ebuilds.info has its own USE flag and dependency endpoints (table below), but `eb` does not use them: the state of a flag and whether a dependency is satisfied depend on the local configuration, which only Portage knows.

## ebuilds.info

[ebuilds.info](https://ebuilds.info/) is an index of ebuilds from the `gentoo` repository and several hundred overlays. As of 2026-09-10 the `/api/v1/overlays` list had 457 entries. The API requires no authentication.

### API documentation

The documentation is at <https://ebuilds.info/docs>. It is a JavaScript application (Angular), so simply fetching the page returns an empty HTML skeleton. The content of the documentation is in one of the application's JS files and was read from there on 2026-09-10. All endpoints are `GET`:

| Group | Endpoint | Description from the documentation |
|---|---|---|
| Search | `/api/v1/search` | full-text search; parameters `q`, `category`, `overlay`, `arch`, `maintainer`, `limit` (default 50, max 250), `offset` |
| Packages | `/api/v1/packages/{category}/{name}` | package details with all ebuilds; the main repository by default, the `overlay` parameter selects an overlay |
| | `/api/v1/packages/category/{category}` | packages in a category |
| | `/api/v1/packages/categories` | categories with package counts |
| | `/api/v1/packages/latest` | recently added ebuilds |
| | `/api/v1/packages/{category}/{name}/upstream` | information about the upstream version |
| | `/api/v1/packages/{category}/{name}/deps` | dependency graph; `ebuild_id`, `depth` (1-4) |
| USE Flags | `/api/v1/packages/useflags` | USE flags with usage counts and descriptions |
| | `/api/v1/packages/useflag/{flag}` | packages using a flag |
| Overlays | `/api/v1/overlays` | all overlays with statistics |
| | `/api/v1/overlays/{name}` | overlay details |
| | `/api/v1/overlays/{name}/packages` | packages in an overlay |
| Dependency Graph | `/api/v2/graph/{category}/{name}` | a ready-made dependency graph; `dir` = `fwd` or `rev` |
| News & Security | `/api/v1/news`, `/api/v1/news/{slug}` | Gentoo project news |
| | `/api/v1/glsa` | Gentoo Linux Security Advisories; `limit`, `offset` |
| | `/api/v1/portage-news`, `/api/v1/portage-news/{itemId}`, `/api/v1/portage-news/package/{category}/{name}` | Portage news (GLEP 42) |
| Stats | `/api/v1/stats` | global statistics |
| Feeds | `/feed.xml`, `/sitemap.xml` | RSS and sitemap |

**Rate limit:** according to the documentation, 60 requests per minute from one IP address, and responses are supposed to carry the standard rate-limit headers. The responses checked on 2026-09-10 had no such headers.

`eb` uses only two endpoints: `/api/v1/packages/{category}/{name}` and `/api/v1/search`.

### Response format

The documentation does not describe the structure of the responses. The fields below come from real responses from 2026-09-10.

`GET /api/v1/packages/dev-util/github-cli` (abridged):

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

The fields `eb` uses:

| Field | Type | Notes |
|---|---|---|
| `overlay` | string | the overlay the response refers to |
| `ebuilds[].version` | string | the version with the revision, as in the ebuild's file name (`0-r2`) |
| `ebuilds[].slot` | string | the slot |
| `ebuilds[].keywords` | string or `null` | `null` among others for live ebuilds |
| `ebuilds[].historic` | boolean | `true` for ebuilds removed from the repository that the index still remembers |
| `otherOverlays` | list of names or `null` | other overlays with the same package |

`GET /api/v1/search?q=github-cli` (abridged):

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

The results contain one row per package and overlay pair. The search is full-text: `q=github-cli` returns 92 results, including `acct-group/github-exporter` and emacs packages.

### Observed behaviour

- **Without the `overlay` parameter** the package endpoint returns `gentoo` if `gentoo` has the package. Otherwise it returns an arbitrary overlay that has it. For `dev-util/vscode-langservers-extracted` that was `bennypowers`, although the package is also in `guru`.
- **The name in the `overlay` parameter** is case-sensitive: `overlay=guru` works, `overlay=GURU` gives 404. Some overlays have capital letters in their name, e.g. `Miezhiko`.
- **An unknown package or overlay** gives HTTP 404 with an error description in JSON (RFC 9110):

  ```json
  {"type": "https://tools.ietf.org/html/rfc9110#section-15.5.5", "title": "Not Found", "status": 404, "traceId": "..."}
  ```

- **`historic` versions** reach back only to when indexing of the given repository began (`firstSeen`). For `github-cli` the index remembers the removed `2.92.0`, `2.93.0` and `2.94.0`, but nothing older.
- **Private and local repositories are not in the index**, e.g. `overlay-nuda` and `gentstore` from the tested system. `gentoo`, `guru` and `hyproverlay` are.

### How `eb` uses the API

#### Default mode

One request:

```text
GET /api/v1/packages/{category}/{name}?overlay=gentoo
```

The `overlay=gentoo` parameter is always passed, because without it the API could return a different overlay (see above). Ebuilds from the response that are not in the local `gentoo` get `INFO` = `not synced`, with two exceptions:

- **`historic` ebuilds** are skipped,
- **a version older than the oldest local version of this package in `gentoo`** is skipped (this does not apply to live). The index sometimes lags, and such a version has most likely already been removed locally rather than being new. When there is no local version from that repository at all, only `historic` versions are skipped.

#### With `--all-repos`

1. `GET /api/v1/packages/{category}/{name}` without `overlay` returns the first overlay and the `otherOverlays` list.
2. For each overlay in `otherOverlays` there is one more request with `?overlay=NAME`.
3. Each overlay is judged as follows:
   - **configured locally** (e.g. `gentoo`, `guru`): versions that are missing locally get `not synced`, with the same exceptions as above,
   - **not configured:** all its versions (except `historic`) get `not configured`.

When a bare name matches nothing locally, `eb` first looks it up through the search endpoint:

```text
GET /api/v1/search?q=NAME&limit=250&offset=0
```

From the results it picks the packages with exactly that name. It fetches at most 4 pages of 250 results. Several different atoms mean an ambiguous name (code `2`).

#### Rules for merging with local data

- **Precedence:** the API never overrides local data. For the same version in the same repository the local tree wins and the API row is skipped.
- **Updates:** `Latest stable`, `Latest testing` and the summary are computed from the local tree only. `not synced` and `not configured` versions can appear only in the `Newer upstream` row.
- **Statuses:** versions from the API get their status by the same rules as local ones, see [statuses.md](statuses.md).

### Number of requests

| Invocation | Requests |
|---|---|
| `eb PACKAGE` | 1 |
| `eb PACKAGE --all-repos` | 1 + the number of overlays in `otherOverlays` (6 for `app-editors/vscode`) |
| `eb NAME --all-repos`, when the name is not available locally | up to 4 `/search` requests, then as above |
| `eb PACKAGE --offline`, `eb --list-repos` | 0 |

### Network errors

Every request has a timeout of 10 seconds. Each of the problems below ends the use of the API for that run, and `eb` prints one warning on stderr and carries on with the local data:

- **no connection or a timeout,**
- **an HTTP code other than 200 and 404,** e.g. 429 after exceeding the rate limit, or 500,
- **a response that is not valid JSON** or has an unexpected structure,
- **no `httpx` module.**

The warning message:

```text
warning: ebuilds.info unavailable, showing local Portage tree only
```

A 404 response is not an error. It means the given overlay does not have this package. With `--offline` `eb` does not connect to the network and does not even import `httpx`.
