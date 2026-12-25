"""Network layer: host allowlist, cache, timeout, bounded retry, rate limiting, replay.

Only bibliographic identifiers and search strings leave the machine, never the manuscript.
Failures raise AccessError, so a network problem can never look like a negative result."""
import datetime as dt
import hashlib
import json
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

from . import __version__

# host -> minimum seconds between requests
HOSTS = {"api.crossref.org": 0.35, "api.datacite.org": 0.25, "doi.org": 0.25, "api.openalex.org": 0.2,
         "eutils.ncbi.nlm.nih.gov": 0.4, "www.ebi.ac.uk": 0.25, "api.semanticscholar.org": 1.1,
         "export.arxiv.org": 3.0, "openlibrary.org": 0.5, "doaj.org": 0.55}
MAX_BYTES = 8_000_000
STRIKES, PAUSE = 3, 60  # failed requests in a row before a host is left alone, and for how many seconds


class AccessError(Exception):
    """The source could not be consulted (timeout, block, rate limit, server error)."""


class _NoForeignRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl)
        if u.scheme != "https" or u.hostname not in HOSTS:
            raise AccessError(f"redirect to a host that is not allowed: {u.hostname}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _transport(url, headers, timeout):
    opener = urllib.request.build_opener(_NoForeignRedirect)
    try:
        with opener.open(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            return r.status, dict(r.headers), r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read(100_000)


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Client:
    def __init__(self, cache_dir=None, offline=False, timeout=15, retries=2, max_age_days=30,
                 transport=None, sleep=time.sleep, clock=time.monotonic):
        self.cache = pathlib.Path(cache_dir) if cache_dir else None
        if self.cache:
            self.cache.mkdir(parents=True, exist_ok=True)
        self.offline, self.timeout, self.retries, self.max_age = offline, timeout, retries, max_age_days
        self.transport, self.sleep, self.clock = transport or _transport, sleep, clock
        self.last, self.down, self.pending = {}, {}, []
        self.strikes, self.gap, self.answered = {}, {}, set()

    def recheck(self):
        """Allow one quick request to each host that was left alone, except those that a proxy refuses."""
        self.down = {h: (err, 0 if pause != float("inf") else pause, pause) for h, (err, _, pause) in self.down.items()}

    # -- cache ---------------------------------------------------------------
    def _path(self, url):
        return self.cache / (hashlib.sha256(url.encode()).hexdigest()[:32] + ".json")

    def _load(self, url):
        if not self.cache or not self._path(url).exists():
            return None
        e = json.loads(self._path(url).read_text(encoding="utf-8"))
        if not self.offline:
            age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(e["accessed"].replace("Z", "+00:00"))
            if age.days > self.max_age:
                return None
        return e

    def store(self, url, status, body, accessed=None, via="direct"):
        e = {"url": url, "status": status, "accessed": accessed or now(), "via": via, "body": body}
        if self.cache:
            self._path(url).write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")
        return e

    def import_bundle(self, path):
        """Load responses fetched with another tool (a browser, a web-fetch tool).
        Format: [{"url", "status", "accessed", "body"}]"""
        n = 0
        for e in json.loads(pathlib.Path(path).read_text(encoding="utf-8")):
            host = urllib.parse.urlparse(e["url"]).hostname
            if host not in HOSTS:
                raise ValueError(f"host not allowed in bundle: {host}")
            if not isinstance(e.get("status"), int) or not e.get("accessed"):
                raise ValueError("each bundle entry needs an integer status and an accessed time")
            self.store(e["url"], e["status"], e["body"], e["accessed"], via=e.get("via", "imported"))
            n += 1
        return n

    # -- fetch ---------------------------------------------------------------
    def get(self, url, secret_params=None, secret_headers=None):
        """Return {"url","status","accessed","body"}; status is 200 or 404. Else AccessError.
        `url` never holds credentials, so it is safe to cache and to print as evidence."""
        host = urllib.parse.urlparse(url).hostname
        if not url.startswith("https://") or host not in HOSTS:
            raise AccessError(f"host not allowed: {host}")
        hit = self._load(url)
        if hit:
            if hit["status"] in (200, 404):
                return hit
            raise AccessError(f"{host}: HTTP {hit['status']} (recorded)")
        if self.offline:
            if url not in self.pending:
                self.pending.append(url)
            raise AccessError(f"{host}: offline, no stored response")
        if host in self.down:
            err, until, _ = self.down[host]
            if self.clock() < until:
                raise AccessError(err)
        probe = host in self.down  # one quick request, no waiting: is the host back?
        real = url
        if secret_params:
            real += ("&" if "?" in url else "?") + urllib.parse.urlencode(secret_params)
        mail = os.environ.get("CVP_MAILTO")
        headers = {"Accept": "application/json",
                   "User-Agent": f"citation-validator-prib/{__version__}" + (f" (mailto:{mail})" if mail else ""),
                   **(secret_headers or {})}
        err, refused = "unknown error", False
        for attempt in range(1 if probe else self.retries + 1):
            wait = max(HOSTS[host], self.gap.get(host, 0)) - (self.clock() - self.last.get(host, -1e9))
            if wait > 0:
                self.sleep(wait)
            self.last[host] = self.clock()
            delay = 1.5 * 2 ** attempt
            try:
                status, rh, raw = self.transport(real, headers, self.timeout)
            except AccessError:
                raise
            except Exception as e:  # timeout, DNS, TLS, proxy refusal
                err = f"{host}: {type(e).__name__}: {getattr(e, 'reason', e)}"
                if "403" in err or "407" in err:  # refused by a proxy: retrying cannot help
                    refused = True
                    break
            else:
                if status in (200, 404):
                    if len(raw) > MAX_BYTES:
                        raise AccessError(f"{host}: response too large")
                    text = raw.decode("utf-8", "replace")
                    try:
                        body = json.loads(text)
                    except ValueError:
                        body = text
                    self.strikes[host] = 0
                    self.down.pop(host, None)
                    self.answered.add(host)
                    return self.store(url, status, body)
                err = f"{host}: HTTP {status}"
                if status not in (408, 425, 429, 500, 502, 503, 504):
                    raise AccessError(err)
                if status == 429:  # ask more slowly from here on
                    self.gap[host] = min(5.0, 2 * max(HOSTS[host], self.gap.get(host, 0)))
                ra = next((v for k, v in rh.items() if k.lower() == "retry-after"), "")
                if str(ra).isdigit():
                    delay = min(int(ra), 30)
            if attempt < self.retries and not probe:
                self.sleep(delay)
        # One slow or refused request must not cost the rest of the audit, so a host that has answered before gets several
        # chances. One that never answered (a service that wants a key) gets one. Then it is left alone, and each failed
        # check doubles the pause.
        self.strikes[host] = self.strikes.get(host, 0) + 1
        if refused or probe or host not in self.answered or self.strikes[host] >= STRIKES:
            pause = float("inf") if refused else 2 * self.down[host][2] if probe else PAUSE
            self.down[host] = (err, self.clock() + pause, pause)
        raise AccessError(err)
