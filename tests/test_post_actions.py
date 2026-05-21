import pytest

from tistory_blog_mcp.automation.category_actions import normalize_blog_name as normalize_category_blog_name
from tistory_blog_mcp.automation.post_actions import (
    TistoryBlogPostError,
    normalize_blog_name,
)


def test_normalize_blog_name_accepts_subdomain(monkeypatch):
    monkeypatch.setattr("tistory_blog_mcp.automation.post_actions.config.TISTORY_BLOG_NAME", "sample")

    assert normalize_blog_name(None) == "sample"
    assert normalize_blog_name("sample.tistory.com") == "sample"


def test_normalize_blog_name_rejects_url_like_value():
    with pytest.raises(TistoryBlogPostError):
        normalize_blog_name("https://sample.tistory.com")


def test_category_blog_name_normalization_matches_post_actions(monkeypatch):
    monkeypatch.setattr("tistory_blog_mcp.automation.category_actions.config.TISTORY_BLOG_NAME", "sample")

    assert normalize_category_blog_name(None) == "sample"
    assert normalize_category_blog_name("sample.tistory.com") == "sample"
