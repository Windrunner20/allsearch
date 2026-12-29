from __future__ import annotations

import pytest

from allsearch.models import ProviderResultItem, ProviderSearchResult, ResultItem
from allsearch.quality import (
    access_issue,
    content_quality_issue,
    evaluate_primary_sufficiency,
    select_urls_for_scrape,
)


def test_insufficient_without_citations(base_config):
    primary = ProviderSearchResult(
        provider="xai", query="q", answer="long " * 100, results=[], citations=[]
    )
    result = evaluate_primary_sufficiency(primary, base_config, depth="balanced")
    assert result.sufficient is False
    assert any("citations" in r or "long_answer" in r for r in result.reasons)


def test_sufficient_with_domains(base_config):
    primary = ProviderSearchResult(
        provider="xai",
        query="q",
        answer="ok",
        results=[
            ProviderResultItem(title="a", url="https://a.com/1", provider="xai"),
            ProviderResultItem(title="b", url="https://b.com/2", provider="xai"),
            ProviderResultItem(title="c", url="https://c.com/3", provider="xai"),
        ],
        citations=[
            {"title": "a", "url": "https://a.com/1"},
            {"title": "b", "url": "https://b.com/2"},
            {"title": "c", "url": "https://c.com/3"},
        ],
    )
    result = evaluate_primary_sufficiency(primary, base_config, depth="balanced")
    assert result.sufficient is True


def test_select_urls_prefers_empty_snippet():
    results = [
        ResultItem(id="r1", title="1", url="https://example.com/1", snippet="has", provider="xai"),
        ResultItem(id="r2", title="2", url="https://example.com/2", snippet="", provider="xai"),
    ]
    urls = select_urls_for_scrape(results, budget=1)
    assert urls == ["https://example.com/2"]


def test_content_quality_markers():
    assert content_quality_issue("") == "empty_content"
    assert (
        content_quality_issue(
            "please complete the captcha challenge to continue browsing this site now"
        )
        == "anti_bot_shell"
    )


def test_sufficiency_domain_include_blocks_all(base_config):
    primary = ProviderSearchResult(
        provider="xai",
        query="q",
        answer="ok",
        results=[
            ProviderResultItem(title="a", url="https://a.com/1", provider="xai"),
            ProviderResultItem(title="b", url="https://b.com/2", provider="xai"),
        ],
        citations=[
            {"title": "a", "url": "https://a.com/1"},
            {"title": "b", "url": "https://b.com/2"},
        ],
    )
    result = evaluate_primary_sufficiency(
        primary, base_config, depth="balanced", include_domains=["example.com"]
    )
    assert result.sufficient is False
    assert "domain_filter_not_satisfied" in result.reasons
    assert result.citation_count == 0


def test_sufficiency_domain_include_keeps_matching_only(base_config):
    primary = ProviderSearchResult(
        provider="xai",
        query="q",
        answer="ok",
        results=[
            ProviderResultItem(title="a", url="https://example.com/a", provider="xai"),
            ProviderResultItem(title="b", url="https://b.com/2", provider="xai"),
        ],
        citations=[
            {"title": "a", "url": "https://example.com/a"},
            {"title": "b", "url": "https://b.com/2"},
        ],
    )
    result = evaluate_primary_sufficiency(
        primary, base_config, depth="balanced", include_domains=["example.com"]
    )
    assert result.citation_count == 1
    assert result.unique_domains == 1
    assert "domain_filter_not_satisfied" not in result.reasons


def test_sufficiency_exclude_reduces_counts(base_config):
    primary = ProviderSearchResult(
        provider="xai",
        query="q",
        answer="ok",
        results=[
            ProviderResultItem(title="a", url="https://a.com/1", provider="xai"),
            ProviderResultItem(title="b", url="https://b.com/2", provider="xai"),
            ProviderResultItem(title="c", url="https://c.com/3", provider="xai"),
        ],
        citations=[
            {"title": "a", "url": "https://a.com/1"},
            {"title": "b", "url": "https://b.com/2"},
            {"title": "c", "url": "https://c.com/3"},
        ],
    )
    result = evaluate_primary_sufficiency(
        primary, base_config, depth="balanced", exclude_domains=["c.com"]
    )
    # Excluded domain no longer counts toward evidence.
    assert result.citation_count == 2
    assert result.unique_domains == 2


def test_urls_only_in_answer_text_are_not_evidence(base_config):
    primary = ProviderSearchResult(
        provider="xai",
        query="q",
        answer="ok",
        results=[
            ProviderResultItem(
                title=name,
                url=f"https://{name}.com/1",
                provider="xai",
                metadata={"from_answer": True},
            )
            for name in ("a", "b", "c")
        ],
        citations=[],
    )
    result = evaluate_primary_sufficiency(primary, base_config, depth="balanced")
    assert result.sufficient is False
    assert result.citation_count == 0


@pytest.mark.parametrize(
    "shell,expected",
    [
        ('{"error_code":300031,"msg":"当前笔记暂时无法浏览"}', {"login_required", "captcha"}),
        ("error_code=300011 请打开小红书客户端", {"login_required", "captcha"}),
        ("当前笔记暂时无法浏览，请稍后再试", "login_required"),
        ("笔记不可见", "login_required"),
        ("请打开小红书客户端查看完整内容", "login_required"),
        ("安全验证：请完成滑动验证", "captcha"),
        ("安全限制：访问受限，请稍后再试", "captcha"),
    ],
)
def test_access_issue_detects_xhs_and_cn_restriction_shells(shell, expected):
    result = access_issue(shell)
    if isinstance(expected, set):
        assert result in expected
    else:
        assert result == expected


def test_access_issue_ignores_normal_articles_with_topic_words():
    normal = "正常的小红书笔记讨论 OrbStack 与 Docker 的内存占用。" * 20
    assert access_issue(normal) is None
    long_article = "这是一篇很长的正常文章。" * 600 + " 安全限制 300031"
    assert access_issue(long_article) is None
