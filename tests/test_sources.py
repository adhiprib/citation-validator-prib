"""Adapters against small mock replies in each service's format."""
import json

from cvp import sources as S
from cvp.net import Client


def client(body):
    return Client(transport=lambda u, h, t: (200, {}, (body if isinstance(body, str) else json.dumps(body)).encode()), sleep=lambda s: None)


def test_pubmed():
    r = S.pubmed_id(client({"result": {"9500320": {
        "pubdate": "1998 Feb 28", "epubdate": "", "source": "Lancet", "authors": [{"name": "Wakefield AJ"}], "title": "Ileal hyperplasia.",
        "volume": "351", "issue": "9103", "pages": "637-41", "pubtype": ["Journal Article", "Retracted Publication"],
        "articleids": [{"idtype": "doi", "value": "10.1016/s0140-6736(97)11096-0"}]}}}), "9500320")
    assert (r["authors"][0], r["years"], r["retracted"], r["doi"]) == ({"family": "Wakefield", "given": "AJ"}, [1998], True, "10.1016/s0140-6736(97)11096-0")
    assert S.pubmed_id(client({"result": {"1": {"error": "cannot get document summary"}}}), "1") is None


def test_arxiv():
    x = ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><published>2017-06-12T00:00:00Z</published><updated>2023-08-02T00:00:00Z</updated>'
         '<title>Attention Is\n All You Need</title><author><name>Ashish Vaswani</name></author></entry></feed>')
    r = S.arxiv_id(client(x), "1706.03762v7")
    assert (r["title"], r["years"], r["authors"][0]["family"]) == ("Attention Is All You Need", [2017, 2023], "Vaswani")
    assert S.arxiv_id(client('<feed xmlns="http://www.w3.org/2005/Atom"></feed>'), "9999.99999") is None


def test_open_library():
    r = S.openlibrary_isbn(client({"ISBN:9780471457282": {"title": "Fundamentals", "subtitle": "a text", "authors": [{"name": "Frank P. Incropera"}],
                                                          "publish_date": "March 2006", "publishers": [{"name": "Wiley"}], "url": "https://openlibrary.org/books/X"}}), "9780471457282")
    assert (r["years"], r["alt_titles"], r["authors"][0]["family"]) == ([2006], ["Fundamentals: a text"], "Incropera")
    assert S.openlibrary_isbn(client({}), "1") is None
    r = S.openlibrary_search(client({"docs": [{"key": "/works/W1", "title": "Fundamentals", "author_name": ["F Incropera"], "publish_year": [2007, 1981]}]}), {"title": "Fundamentals"})
    assert r[0]["years"] == [1981, 2007] and r[0]["evidence_url"] == "https://openlibrary.org/works/W1"


def test_semantic_scholar_openalex_europepmc():
    r = S.s2_search(client({"data": [{"title": "T", "year": 2020, "venue": "V", "externalIds": {"DOI": "10.1000/X"}, "authors": [{"name": "A Smith"}],
                                      "journal": {"name": "J", "volume": " 3 "}, "url": "https://www.semanticscholar.org/p"}]}), {"title": "T"})[0]
    assert (r["doi"], r["volume"], r["container"]) == ("10.1000/x", "3", ["J", "V"])
    r = S.openalex_search(client({"results": [{"id": "https://openalex.org/W1", "doi": "https://doi.org/10.1000/X", "title": "T", "publication_year": 2020,
                                               "is_retracted": True, "biblio": {"first_page": "1", "last_page": "9"}, "authorships": []}]}), {"title": "T"})[0]
    assert r["retracted"] and r["pages"] == "1-9"
    r = S.europepmc_search(client({"resultList": {"result": [{"id": "1", "source": "MED", "title": "T.", "pubYear": "2020", "authorList": {"author": [{"lastName": "Smith", "initials": "A"}]},
                                                              "pubTypeList": {"pubType": ["Retracted Publication"]}, "journalInfo": {"volume": "3", "journal": {"title": "J"}}}]}}), {"title": "T"})[0]
    assert r["retracted"] and r["title"] == "T" and r["evidence_url"] == "https://europepmc.org/article/MED/1"
