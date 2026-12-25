import json
import pathlib
import sys
import urllib.parse

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
FIX = ROOT / "tests" / "fixtures"


def cr(doi="10.1000/x", title="Heat transfer in packed beds", authors=("Smith", "Jones"), year=2020, journal="Journal of Heat Transfer",
       volume="12", issue="3", page="1-9", type="journal-article", **kw):
    m = {"DOI": doi, "title": [title], "author": [{"family": a, "given": "A"} for a in authors], "issued": {"date-parts": [[year]]},
         "container-title": [journal], "volume": volume, "issue": issue, "page": page, "type": type}
    m.update(kw)
    return m


class Web:
    """Mock network. works: DOI -> record. search: rows for any search. fail: host -> status or exception."""

    def __init__(self, works=(), search=(), fail=None, agency=None):
        self.works = {w["DOI"].lower(): w for w in works}
        self.search, self.fail, self.agency, self.calls = list(search), fail or {}, agency or {}, []

    def __call__(self, url, headers, timeout):
        self.calls.append((url, headers))
        u = urllib.parse.urlparse(url)
        f = self.fail.get(u.hostname)
        if isinstance(f, Exception):
            raise f
        if f:
            return f, {"Retry-After": "1"}, b"{}"
        path = urllib.parse.unquote(u.path)
        body = {}
        if u.hostname == "api.crossref.org":
            if path == "/works":
                body = {"message": {"items": self.search}}
            else:
                w = self.works.get(path[len("/works/"):].lower())
                if not w:
                    return 404, {}, b"Resource not found."
                body = {"message": w}
        elif u.hostname == "doi.org":
            d = path[len("/ra/"):]
            body = [{"DOI": d, "RA": self.agency[d]}] if d in self.agency else [{"DOI": d, "status": "DOI does not exist"}]
        elif u.hostname == "api.openalex.org":
            body = {"results": []}
        elif u.hostname == "api.semanticscholar.org":
            body = {"data": []}
        elif u.hostname == "openlibrary.org":
            body = {"docs": []}
        elif u.hostname == "www.ebi.ac.uk":
            body = {"resultList": {"result": []}}
        return 200, {}, json.dumps(body).encode()


@pytest.fixture
def run():
    from cvp.extract import parse_reference
    from cvp.net import Client
    from cvp.verify import verify

    def go(raw, web=None, manual=(), leads=(), web_note=None, **over):
        ref = {"id": "R1", "label": None, "raw": raw, **parse_reference(raw), **over}
        return verify(ref, Client(transport=web or Web(), sleep=lambda s: None), manual=manual, leads=leads, web_note=web_note)
    return go
