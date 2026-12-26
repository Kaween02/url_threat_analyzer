import pytest

from app.analyzer import analyze_url


def test_plain_https_url_is_safe():
    result = analyze_url("https://example.com")
    assert result["risk"] == "Safe"
    assert result["score"] == 0


def test_missing_scheme_is_normalized():
    result = analyze_url("example.com")
    assert result["normalized_url"] == "https://example.com"


def test_http_adds_points():
    result = analyze_url("http://example.com")
    assert result["risk"] == "Low Risk"
    assert result["score"] == 15


def test_ip_host_is_high_risk():
    result = analyze_url("http://192.168.1.10/login")
    assert result["risk"] == "High Risk"


def test_at_symbol_is_flagged():
    result = analyze_url("https://example.com@evil.tk")
    assert result["risk"] == "High Risk"


def test_shortener_is_flagged():
    result = analyze_url("https://bit.ly/abc123")
    assert result["risk"] == "Suspicious"


def test_brand_in_subdomain_is_flagged():
    result = analyze_url("https://paypal.com.account-check.tk/login")
    assert result["risk"] == "High Risk"


def test_suspicious_word_does_not_match_inside_words():
    result = analyze_url("https://accountant.com")
    assert result["risk"] == "Safe"


def test_suspicious_token_in_path_is_flagged():
    result = analyze_url("https://example.com/account/verify")
    assert result["risk"] == "Low Risk"
    assert any("account" in item for item in result["indicators"])


def test_non_standard_port_is_flagged():
    result = analyze_url("https://example.com:8080")
    assert any("8080" in item for item in result["indicators"])


def test_punycode_is_flagged():
    result = analyze_url("https://xn--pple-43d.com")
    assert any("punycode" in item for item in result["indicators"])


def test_spaces_are_rejected():
    with pytest.raises(ValueError):
        analyze_url("https://example .com")


def test_empty_value_is_rejected():
    with pytest.raises(ValueError):
        analyze_url("   ")


def test_non_http_scheme_is_rejected():
    with pytest.raises(ValueError):
        analyze_url("ftp://example.com")
