"""Offline tests for web-mcp parsing and fetching logic (no network calls)."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from web_wrapper import WebWrapper, ACCEPT_HEADER


def make_response(status=200, content_type="text/html", body=b"<html><body><p>hi</p></body></html>", ok=True):
    resp = MagicMock()
    resp.status_code = status
    resp.ok = ok
    resp.headers = {"Content-Type": content_type}
    resp.content = body
    resp.text = body.decode("utf-8", errors="ignore") if isinstance(body, bytes) else body
    return resp


@pytest.fixture
def wrapper():
    return WebWrapper(MagicMock())


# ---------------------------------------------------------------------------
# Accept header
# ---------------------------------------------------------------------------

def test_accept_header_prefers_markdown():
    assert "text/markdown" in ACCEPT_HEADER
    assert "text/html" in ACCEPT_HEADER


# ---------------------------------------------------------------------------
# get_text_for_url
# ---------------------------------------------------------------------------

def test_html_page_converted_locally(wrapper):
    with patch("web_wrapper.requests.get", return_value=make_response()) as mock_get:
        code, text, desc, links = wrapper.get_text_for_url("https://example.com/page")
    assert code == 200
    assert "hi" in text
    mock_get.assert_called_once()
    assert mock_get.call_args.kwargs["headers"] == {"Accept": ACCEPT_HEADER}


def test_markdown_response_used_directly(wrapper):
    md_body = b"---\ntitle: T\n---\n\n# Hello\n\nSome **content**."
    resp = make_response(content_type="text/markdown; charset=utf-8", body=md_body)
    with patch("web_wrapper.requests.get", return_value=resp):
        code, text, desc, links = wrapper.get_text_for_url("https://cf-site.example.com/")
    assert code == 200
    assert "Some **content**." in text
    cached = wrapper._web_cache["https://cf-site.example.com/"]
    assert cached["markdown"] == md_body.decode()


def test_error_response_returns_status(wrapper):
    resp = make_response(status=404, ok=False, body=b"not found")
    with patch("web_wrapper.requests.get", return_value=resp):
        code, text, desc, links = wrapper.get_text_for_url("https://example.com/missing")
    assert code == 404
    assert "not found" in text


def test_non_html_goes_to_goggles(wrapper):
    resp = make_response(content_type="application/pdf", body=b"%PDF-1.4 fake")
    wrapper.goggles.extract_text.return_value = (200, {"text": "pdf text", "description": "a pdf"})
    with patch("web_wrapper.requests.get", return_value=resp):
        code, text, desc, links = wrapper.get_text_for_url("https://example.com/file.pdf")
    assert code == 200
    assert text == "pdf text"
    wrapper.goggles.extract_text.assert_called_once()


def test_request_exception_returns_500(wrapper):
    import requests as requests_mod
    with patch("web_wrapper.requests.get", side_effect=requests_mod.RequestException("boom")):
        code, text, desc, links = wrapper.get_text_for_url("https://example.com/down")
    assert code == 500
    assert "boom" in text


# ---------------------------------------------------------------------------
# get_markdown_for_url + cache
# ---------------------------------------------------------------------------

def test_get_markdown_for_url(wrapper):
    with patch("web_wrapper.requests.get", return_value=make_response(body=b"<html><body><p>hello world</p></body></html>")):
        code, markdown, desc = wrapper.get_markdown_for_url("https://example.com/")
    assert code == 200
    assert "hello world" in markdown


def test_cache_hit_avoids_second_request(wrapper):
    with patch("web_wrapper.requests.get", return_value=make_response()) as mock_get:
        wrapper.get_text_for_url("https://example.com/cached")
        wrapper.get_text_for_url("https://example.com/cached")
    assert mock_get.call_count == 1


# ---------------------------------------------------------------------------
# DuckDuckGo result parsing
# ---------------------------------------------------------------------------

def test_ddg_parse_results():
    from duckduckgo_search import DuckDuckGoSearcher
    html = """
    <div class="result">
      <a class="result__a" href="https://example.com/one">One Title</a>
      <a class="result__snippet" href="#">First snippet</a>
    </div>
    <div class="result">
      <a class="result__a" href="https://example.com/two">Two Title</a>
    </div>
    """
    results = DuckDuckGoSearcher()._parse_results(html)
    assert len(results) == 2
    assert results[0] == {"title": "One Title", "href": "https://example.com/one", "snippet": "First snippet"}
    assert results[1]["snippet"] == ""


# ---------------------------------------------------------------------------
# open_url pagination
# ---------------------------------------------------------------------------

def test_open_url_pagination(wrapper, monkeypatch):
    import app
    monkeypatch.setattr(app, "web_wrapper", wrapper)
    long_md = "x" * 60000
    with patch("web_wrapper.requests.get", return_value=make_response(content_type="text/markdown", body=long_md.encode())):
        page1 = app.open_url("https://example.com/big", page=1, page_size=25000)
        page2 = app.open_url("https://example.com/big", page=2, page_size=25000)
        page3 = app.open_url("https://example.com/big", page=3, page_size=25000)
    assert page1["pagination"]["total_pages"] == 3
    assert page1["pagination"]["has_more"] is True
    assert len(page1["content"]) == 25000
    assert len(page3["content"]) == 10000
    assert page3["pagination"]["has_more"] is False


def test_open_url_clamps_invalid_pages(wrapper, monkeypatch):
    import app
    monkeypatch.setattr(app, "web_wrapper", wrapper)
    with patch("web_wrapper.requests.get", return_value=make_response(content_type="text/markdown", body=b"hello")):
        result = app.open_url("https://example.com/", page=0, page_size=-5)
    assert result["pagination"]["page"] == 1
    assert result["pagination"]["page_size"] == 1
    assert result["content"] == "h"