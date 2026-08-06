from app.services.text import normalize_keyword, topic_hint


def test_keyword_normalization():
    assert normalize_keyword("  SEO   Tools ") == "seo tools"
    assert normalize_keyword("关键词研究") == "关键词研究"
    assert topic_hint("best seo tools") == "seo tools"
