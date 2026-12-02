# Statuses

*English | [Polski](statuses.pl.md)*

`eb` uses two kinds of status:

- **version status:** the `STATUS` column, separately for every ebuild,
- **summary:** the `Latest stable`, `Latest testing`, `Status` and `Update` rows at the end of the output, for the installed versions.

## Version status for an architecture

The status depends only on the ebuild's `KEYWORDS` and the selected architecture (`ARCH` from Portage or `--arch`). It is never computed globally for all architectures.

The rules are checked in order and the first one that matches wins. The example below is for `amd64`:

1. **`live`**, when either condition holds:
   - the last component of the version consists only of nines, at least four of them: `9999`, `99999999`, `3.15.9999`,
   - the ebuild's `PROPERTIES` contains `live`.

   Live ebuilds usually have empty `KEYWORDS`, which does not make them `unsupported`.
2. **`stable`**: `KEYWORDS` contains `amd64`.
3. **`testing`**: `KEYWORDS` contains `~amd64`.
4. **`unsupported`**: everything else, that is `KEYWORDS` contains `-amd64` or `-*`, has neither `amd64` nor `~amd64`, or is empty.

| `KEYWORDS` | Version | Status for `amd64` |
|---|---|---|
| `amd64 arm64 ~loong ppc64 ~riscv` | 2.96.0 | `stable` |
| `~amd64 ~arm64 ~loong ~ppc64 ~riscv` | 2.100.0 | `testing` |
| `-* amd64 ~arm arm64` | 1.137.0 | `stable` (rule 2 comes before rule 4) |
| `-* arm64` | 1.0 | `unsupported` |
| `~arm64 ~riscv` | 1.0 | `unsupported` |
| `-amd64 ~arm64` | 1.0 | `unsupported` |
| *(empty)* | 9999 | `live` |
| *(empty)* | 1.0 | `unsupported` |

### What the version status does not take into account

- **`ACCEPT_KEYWORDS` and `package.accept_keywords`:** a `~amd64` version stays `testing` even if you have unlocked it.
- **`package.mask`, `package.unmask` and profile masks:** there is no `masked` status. Masks and what Portage actually sees are shown separately by `-m` (see [usage.md](usage.md#masks-and-keywords)).
- **Licences (`ACCEPT_LICENSE`), USE flags and dependencies.** Licences are shown separately by `-l`, USE flags by `-u` and dependencies by `-d`, but they do not affect the status.

The status describes the ebuild, not whether Portage will agree to install it on this system. The latter is shown by `eb PACKAGE -m`.

### Versions from ebuilds.info

The same rules apply. The API does not provide `PROPERTIES`, so `eb` recognises a version from ebuilds.info as live only by its version number.

## Summary

For a package that is not installed:

```text
Installed:      not installed
Latest stable:  2.96.0
Latest testing: 2.100.0
Status:         not installed
```

`Latest stable` and `Latest testing` are then computed from all slots together.

For an installed version `eb` prints `Latest stable` and `Latest testing` from that version's slot, followed by exactly one of the variants below. The conditions are checked in this order:

| # | Situation | Result |
|---|---|---|
| 1 | the installed version is live | `Status: live ebuild installed` |
| 2 | the installed version is no longer in the repository it was installed from | `Status: installed version no longer in tree`<br>+ `Update: X -> Y` if the slot has a newer stable version |
| 3 | the installed version has the `testing` status and the slot has a newer testing or stable version | `Status: update available (testing)`<br>`Update: X -> Y` |
| 4 | the installed version has the `testing` status and there is nothing newer | `Status: up to date (testing)` |
| 5 | the installed version has the `stable` status and is older than `Latest stable` in the slot | `Status: update available`<br>`Update: X -> Y` |
| 6 | the installed version has the `stable` status and is the newest stable in the slot | `Status: up to date` |
| 7 | the installed version has the `unsupported` status, e.g. unlocked with `**` | `Status: update available (unsupported)` + `Update: X -> Y` when the slot has a newer stable or testing version; otherwise `Status: up to date (unsupported)` |

### Details

- **The status of the installed version** is taken from the `KEYWORDS` of the ebuild that is in the tree now, not from the moment of installation. If you installed a version as `~amd64` and it was stabilised later, `eb` treats it as `stable`. Only in variant 2, when the ebuild is gone, does `eb` use the `KEYWORDS` recorded in `/var/db/pkg`.
- **"In the tree"** means the same version in the same repository it was installed from. A version installed from an overlay that the overlay no longer has is "no longer in tree", even if the same version is in `gentoo`.
- **Update candidates** are only ebuilds from the local tree, from the same slot as the installed version, excluding live ebuilds. `not synced` and `not configured` rows are never offered as an `Update`, because Portage cannot install them right now.
- **Versions** are compared with `portage.versions.vercmp`.
- **The channel in parentheses:** `(testing)` or `(unsupported)` after `Status` is the status of the installed version; for a `stable` version there are no parentheses.
- **The testing channel:** for a `~arch` version, a newer **stable** version also counts as an update, not only a testing one. The specification speaks of a "newer testing" version, but reporting `up to date (testing)` when a newer stable version exists would be misleading. `Update` points to the newest stable or testing version in the slot.
- **Variant 7** goes beyond the specification. It covers versions installed despite having no keyword for the architecture.
- **An installed version newer than `Latest stable`** (possible e.g. in variant 3 or 7) is not treated as an update backwards. `eb` never suggests a downgrade.

### Examples

A stable version, a newer stable exists:

```text
Latest stable:  2.96.0
Latest testing: 2.100.0
Status:         update available
Update:         2.95.0 -> 2.96.0
```

A testing version, a newer testing exists:

```text
Latest stable:  none
Latest testing: 1.94.121
Status:         update available (testing)
Update:         1.94.117 -> 1.94.121
```

A version removed from the tree:

```text
Latest stable:  2.96.0
Latest testing: 2.100.0
Status:         installed version no longer in tree
Update:         2.92.0 -> 2.96.0
```

## Several slots

Every installed version, that is every slot, is judged separately, against the ebuilds of its own slot. `Latest stable` and `Latest testing` are then also computed for each slot separately. Slots are printed starting from the newest installed version:

```text
Installed:      3.14.7 (gentoo), 3.13.15 (gentoo)

Slot 3.14:
  Latest stable:  3.14.7
  Latest testing: none
  Status:         up to date

Slot 3.13:
  Latest stable:  3.13.15
  Latest testing: 3.13.16
  Status:         update available (testing)
  Update:         3.13.15 -> 3.13.16
```

With a single installed slot the rows have no `Slot` header or indentation, and `Latest stable` and `Latest testing` refer only to the slot of the installed version. Other slots can be seen in the table.

That is why `Latest` computed from all slots together appears only for a package that is not installed. Comparing versions across slots can be misleading: `dev-lang/python` has free-threading versions in the `3.13t` and `3.14t` slots, numbered from `0.` (e.g. `0.3.14.7`), so a global `Latest testing` could show `0.3.14.7` next to `Latest stable: 3.14.7`.

## Slots and subslots

`SLOT` sometimes contains a subslot, e.g. `0/3` for `dev-libs/openssl`. `eb` compares and displays only the main slot (`0`). A subslot change does not create a separate slot; it only forces a rebuild of the dependent packages.
