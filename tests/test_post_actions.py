import pytest

from tistory_blog_mcp.automation.category_actions import normalize_blog_name as normalize_category_blog_name
from tistory_blog_mcp.automation.post_actions import (
    TistoryBlogPostError,
    _looks_like_html,
    normalize_blog_name,
)


def test_normalize_blog_name_accepts_subdomain(monkeypatch):
    monkeypatch.setattr("tistory_blog_mcp.automation.post_actions.config.TISTORY_BLOG_NAME", "sample")

    assert normalize_blog_name(None) == "sample"
    assert normalize_blog_name("sample.tistory.com") == "sample"
    assert normalize_blog_name("https://sample.tistory.com") == "sample"
    assert normalize_blog_name("https://sample.tistory.com/manage") == "sample"


def test_normalize_blog_name_rejects_invalid_value():
    with pytest.raises(TistoryBlogPostError):
        normalize_blog_name("https://example.com")


def test_category_blog_name_normalization_matches_post_actions(monkeypatch):
    monkeypatch.setattr("tistory_blog_mcp.automation.category_actions.config.TISTORY_BLOG_NAME", "sample")

    assert normalize_category_blog_name(None) == "sample"
    assert normalize_category_blog_name("sample.tistory.com") == "sample"
    assert normalize_category_blog_name("https://sample.tistory.com/manage") == "sample"


def test_looks_like_html_detects_tistory_article_html():
    assert _looks_like_html(
        "<!doctype html><html><body><article><h1>제목</h1></article></body></html>"
    )
    assert _looks_like_html("<section><h2>본문</h2><p>내용</p></section>")
    assert not _looks_like_html("일반 텍스트 본문입니다.")
