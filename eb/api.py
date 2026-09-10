"""ebuilds.info, read to fill in what the local tree cannot know: ebuilds added
since the last sync, and overlays that are not configured here.

Only endpoints documented at https://ebuilds.info/docs are used:

    GET /api/v1/packages/{category}/{name}[?overlay=NAME]
    GET /api/v1/search?q=QUERY&limit=N&offset=N

The API allows 60 requests a minute per IP address."""

from eb import __version__
from eb.local import Ebuild, main_slot

BASE_URL = "https://ebuilds.info/api/v1"
TIMEOUT = 10.0
PAGE_SIZE = 250  # the most /search returns per request
SEARCH_PAGES = 4


class ApiError(Exception):
    """ebuilds.info could not be reached, or answered with something unusable."""


class Client:
    def __init__(self):
        # Imported here so that --offline and --list-repos never pay for it.
        try:
            import httpx
        except ImportError as exc:
            raise ApiError("python module 'httpx' not available") from exc
        self._httpx = httpx
        self._http = httpx.Client(
            base_url=BASE_URL,
            timeout=TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": f"eb/{__version__}", "Accept": "application/json"},
        )

    def close(self):
        self._http.close()

    def _get(self, path, params=None):
        """The decoded JSON answer, or None for a 404."""
        try:
            response = self._http.get(path, params=params)
        except self._httpx.HTTPError as exc:
            raise ApiError(f"{path}: {type(exc).__name__}") from exc
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise ApiError(f"{path}: HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            raise ApiError(f"{path}: invalid JSON") from exc

    def package(self, cp, overlay=None):
        """CP as ebuilds.info knows it: (overlay, ebuilds, other overlays), or None.

        Without OVERLAY the API picks one itself -- ::gentoo when it carries the
        package, otherwise any overlay that does. Ebuilds it marks historic have
        been removed from their repository and are left out: nothing can install
        them any more."""
        category, name = cp.split("/", 1)
        data = self._get(f"/packages/{category}/{name}", {"overlay": overlay} if overlay else None)
        if data is None:
            return None
        try:
            repo = str(data["overlay"])
            ebuilds = [
                Ebuild(
                    version=str(e["version"]),
                    slot=main_slot(str(e.get("slot") or "0")),
                    keywords=str(e.get("keywords") or ""),
                    repo=repo,
                )
                for e in data.get("ebuilds") or ()
                if not e.get("historic")
            ]
            others = [str(o) for o in data.get("otherOverlays") or ()]
        except (KeyError, TypeError, AttributeError) as exc:
            raise ApiError(f"unexpected answer for {cp}") from exc
        return repo, ebuilds, others

    def find(self, name):
        """Atoms of every package called NAME in any overlay ebuilds.info indexes.

        /search is a full-text search, so exact names are picked out of its
        results. Paging stops after SEARCH_PAGES to stay inside the rate limit."""
        found = set()
        offset = 0
        for _ in range(SEARCH_PAGES):
            data = self._get("/search", {"q": name, "limit": PAGE_SIZE, "offset": offset})
            try:
                results = data["results"]
                total = int(data["totalCount"])
                found.update(f"{r['category']}/{r['name']}" for r in results if r["name"] == name)
            except (KeyError, TypeError, ValueError) as exc:
                raise ApiError("unexpected answer from /search") from exc
            offset += len(results)
            if not results or offset >= total:
                break
        return sorted(found)
