import os


import socket


import sys





import pytest





sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))





from api.messages_checker import InvalidUrlError, check


from api.messages_checker.scoring import assess


from api.messages_checker.signals import LookalikeSignal, flagged, ok


from api.messages_checker.signals.text_signal import TextSignal





GENUINE_LINKS = [


    "https://www.paypal.com/signin",


    "https://accounts.google.com/signin/v2/identifier?service=mail",


    "https://www.hdfcbank.com/personal/save/accounts/deposit-products",


    "https://www.irs.gov/",


    "paypal.com",


]





LONG_LOGIN_LINKS = [


    "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"


    "?client_id=00000000-0000-0000-0000-000000000000"


    "&response_type=code&redirect_uri=https%3A%2F%2Fexample.com%2Fcallback"


    "&scope=openid+profile+email+offline_access&state=12345"


    "&nonce=678910&prompt=select_account&login_hint=user%40example.com"


    "&mkt=en-US&uaid=8f1c2b7d4e6a9f03b5c8d2e1a4f7b0c3&sso_reload=true",


    "https://www.paypal.com/signin?returnUri=%2Fmyaccount%2Fsummary&locale.x=en_US"


    "&country.x=US&sessionId=9f2c7a1b4e6d8c0a3f5b7d9e1c2a4b6d"


    "&intent=checkout&token=EC-7XK12345ABCDEFG&useraction=commit",


]





LOOKALIKE_LINKS = [


    "https://paypa1.com/login",


    "https://amaz0n.test/ap/signin",


    "https://paypal-login.test/",


    "https://secure-paypal.test/",


    "https://gooogle.test/",


    "https://paypal.com.secure-login.test/",


    "https://paypal.com@evil.test/login",


    "https://hdfc-bank-verify.test/login",


]








@pytest.mark.parametrize("url", GENUINE_LINKS + LONG_LOGIN_LINKS)


def test_genuine_links_are_low_risk(url):


    result = check(url, None, link_signals=[LookalikeSignal()])





    assert result["status"] == "VERIFY", result


    assert result["riskLevel"] == "LOW", result


    assert result["unableToCheck"] is False, result


    assert result["score"] < 0.30, result


    assert result["warning"].startswith("No known warning signs"), result["warning"]


    assert "safe" not in result["warning"].lower(), result["warning"]








@pytest.mark.parametrize("url", LOOKALIKE_LINKS)


def test_lookalike_links_are_flagged(url):


    result = check(url, None)





    assert result["status"] == "REJECT", result


    assert result["riskLevel"] == "HIGH", result


    assert result["signals"], result


    assert any(signal["status"] == "flagged" for signal in result["signals"]), result


    assert result["reasons"], result








def test_lookalike_signal_flags_each_trick_with_a_reason():


    expected = {


        "https://paypa1.com/login": "copies the name",


        "https://paypal.com.secure-login.test/": "subdomain",


        "https://paypal.com@evil.test/login": "'@' sign",


        "http://192.0.2.10/login": "IP address",


        "https://xn--pypal-4ve.com/login": "punycode",


    }


    for url, phrase in expected.items():


        result = check(url, None)


        lookalike = next(


            signal for signal in result["signals"] if signal["name"] == "lookalike_domain"


        )


        assert phrase.lower() in lookalike["detail"].lower(), (url, lookalike)


        assert lookalike["value"] > 0.5, (url, lookalike)








def test_genuine_subdomains_are_not_flagged():


    for url in [


        "https://www.google.com/",


        "https://mail.google.com/mail/u/0/",


        "https://accounts.google.com/",


        "https://login.microsoftonline.com/",


    ]:


        result = check(url, None)


        lookalike = next(


            signal for signal in result["signals"] if signal["name"] == "lookalike_domain"


        )


        assert lookalike["status"] == "ok", (url, lookalike)








def test_ip_address_hosts_are_flagged():


    for url in [


        "http://192.0.2.10/login",


        "https://198.51.100.7/",


        "http://[2001:db8::1]/login",


    ]:


        result = check(url, None)


        assert result["status"] == "REJECT", (url, result)








@pytest.mark.parametrize(


    "url",


    [


        "",


        "   ",


        "not a url",


        "ftp://example.com/file",


        "javascript:alert(1)",


        "mailto:someone@example.com",


        "https://exa mple.com",


        "https://",


        "https://" + "a" * 3000 + ".com",


    ],


)


def test_invalid_input_raises_a_clear_error(url):


    with pytest.raises(InvalidUrlError) as error:


        check(url, None)


    assert str(error.value).strip(), url








def test_http_scheme_is_added_when_missing():


    result = check("paypal.com", None)


    assert result["urlsChecked"] == ["https://paypal.com/"]








def test_text_and_link_are_both_checked_and_higher_risk_wins():


    result = check("https://www.paypal.com/signin", "Urgent: wire the transfer today.", link_signals=[LookalikeSignal()])





    assert result["status"] == "REVIEW", result


    assert result["riskLevel"] == "MEDIUM", result


    names = [signal["name"] for signal in result["signals"]]


    assert "urgency_language" in names and "lookalike_domain" in names, names


    assert result["score"] >= 0.58, result


    assert any("high-pressure" in reason for reason in result["reasons"]), result["reasons"]








def test_every_url_in_text_is_checked_and_the_worst_wins():


    text = "Open https://www.google.com and http://paypa1.test/login now."


    result = check(None, text)





    assert result["status"] == "REJECT", result


    assert len(result["urlsChecked"]) == 2, result["urlsChecked"]


    assert any("paypa1.test" in reason for reason in result["reasons"]), result["reasons"]








def test_url_count_is_limited():


    urls = " ".join(f"https://site{i}.test/page" for i in range(8))


    result = check(urls, None)





    assert len(result["urlsChecked"]) == 5, result["urlsChecked"]


    assert result["urlsSkipped"] == 3, result








def test_a_flagged_signal_is_never_averaged_down():


    results = [


        flagged("lookalike_domain", "Critical lookalike.", 0.88),


        ok("urgency_language", "No pressure wording.", score=0.0),


    ]


    combined = assess(results, {"critical_flag_floor": 0.72})





    assert combined.score >= 0.88


    assert combined.flagged and combined.unable is False








def test_critical_flag_has_a_floor_above_the_reject_line():


    combined = assess(


        [


            flagged("lookalike_domain", "Warning-level typo.", 0.65, severity="critical"),


            ok("urgency_language", "Low score.", score=0.01),


        ],


        {"critical_flag_floor": 0.72},


    )


    assert combined.score >= 0.72








def test_response_matches_the_shared_formats():


    result = check("https://paypa1.test/login", "urgent")


    for key in ("module", "score", "confidence", "signals", "latency_ms", "version"):


        assert key in result, key


    for key in (


        "status",


        "riskLevel",


        "headline",


        "warning",


        "reasons",


        "signals",


        "unableToCheck",


    ):


        assert key in result, key


    assert result["status"] in ("VERIFY", "REVIEW", "REJECT")


    assert result["riskLevel"] in ("LOW", "MEDIUM", "HIGH")


    for signal in result["signals"]:


        assert isinstance(signal["name"], str)


        assert 0.0 <= signal["value"] <= 1.0


        assert signal["severity"] in ("info", "warning", "critical")


        assert isinstance(signal["detail"], str) and signal["detail"]


        assert signal["status"] in ("ok", "flagged", "unavailable")








def test_no_network_connection_is_made(monkeypatch):


    def blocked(*args, **kwargs):


        raise AssertionError("The link check must not open a network connection.")





    monkeypatch.setattr(socket.socket, "connect", blocked)


    monkeypatch.setattr(socket, "create_connection", blocked)





    flagged_result = check("https://paypa1.test/login", "urgent wire transfer", link_signals=[LookalikeSignal()])


    clean_result = check("https://www.google.com/", None, link_signals=[LookalikeSignal()])





    assert flagged_result["status"] == "REJECT"


    assert clean_result["status"] == "VERIFY"








class _FakeResponse:


    def __init__(self, body):


        self._body = body





    def read(self):


        return self._body.encode("utf-8")





    def __enter__(self):


        return self





    def __exit__(self, *args):


        return False








def test_safe_browsing_match_flags_the_link(monkeypatch):


    import json





    from api.messages_checker.signals.safe_browsing_signal import SafeBrowsingSignal


    from api.messages_checker.url_parser import parse_url





    body = json.dumps({"threats": [{"url": "https://evil.test/", "threatTypes": ["MALWARE"]}]})





    def fake_urlopen(request, timeout=None):


        return _FakeResponse(body)





    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)





    signal = SafeBrowsingSignal(api_key="test-key")


    result = signal.evaluate(parse_url("https://example.test/page"))





    assert result.status == "flagged", result


    assert result.score == 1.0


    assert "MALWARE" in result.reason


    assert "test-key" not in result.detail and "test-key" not in result.reason








def test_safe_browsing_no_match_does_not_flag(monkeypatch):


    import json





    from api.messages_checker.signals.safe_browsing_signal import SafeBrowsingSignal


    from api.messages_checker.url_parser import parse_url





    def fake_urlopen(request, timeout=None):


        return _FakeResponse(json.dumps({"threats": [], "cacheDuration": "300s"}))





    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)





    signal = SafeBrowsingSignal(api_key="test-key")


    result = signal.evaluate(parse_url("https://example.test/page"))





    assert result.status == "ok", result


    assert result.score == 0.0








def test_safe_browsing_missing_key_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.delenv("GOOGLE_SAFE_BROWSING_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "api.messages_checker.signals.safe_browsing_signal._resolve_api_key",
        lambda explicit: None,
    )

    from api.messages_checker.signals.safe_browsing_signal import SafeBrowsingSignal
    from api.messages_checker.url_parser import parse_url

    signal = SafeBrowsingSignal(api_key=None)
    result = signal.evaluate(parse_url("https://example.test/page"))





    assert result.status == "unavailable", result


    assert "unavailable" in result.reason.lower()


    assert result.score == 0.0








def test_safe_browsing_timeout_is_unavailable(monkeypatch):


    import socket





    from api.messages_checker.signals.safe_browsing_signal import SafeBrowsingSignal


    from api.messages_checker.url_parser import parse_url





    def fake_urlopen(request, timeout=None):


        raise socket.timeout("timed out")





    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)





    signal = SafeBrowsingSignal(api_key="test-key")


    result = signal.evaluate(parse_url("https://example.test/page"))





    assert result.status == "unavailable", result


    assert "timed out" in result.reason.lower() or "unavailable" in result.reason.lower()








def test_safe_browsing_api_error_is_unavailable(monkeypatch):


    import urllib.error





    from api.messages_checker.signals.safe_browsing_signal import SafeBrowsingSignal


    from api.messages_checker.url_parser import parse_url





    def fake_urlopen(request, timeout=None):


        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)





    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)





    signal = SafeBrowsingSignal(api_key="test-key")


    result = signal.evaluate(parse_url("https://example.test/page"))





    assert result.status == "unavailable", result


    assert "403" in result.detail








def test_safe_browsing_no_match_does_not_cancel_lookalike(monkeypatch):


    import json





    from api.messages_checker import check


    from api.messages_checker.signals import LookalikeSignal, SafeBrowsingSignal





    def fake_urlopen(request, timeout=None):


        return _FakeResponse(json.dumps({"threats": []}))





    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)





    result = check(


        "https://paypa1.test/login",


        None,


        link_signals=[LookalikeSignal(), SafeBrowsingSignal(api_key="test-key")],


    )





    assert result["status"] == "REJECT", result


    assert any(s["name"] == "lookalike_domain" and s["status"] == "flagged" for s in result["signals"])








def test_safe_browsing_match_flags_a_clean_looking_link(monkeypatch):


    import json





    from api.messages_checker import check


    from api.messages_checker.signals import LookalikeSignal, SafeBrowsingSignal





    def fake_urlopen(request, timeout=None):


        return _FakeResponse(json.dumps({"threats": [{"url": "https://example.test/", "threatTypes": ["SOCIAL_ENGINEERING"]}]}))





    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)





    result = check(


        "https://example.test/page",


        None,


        link_signals=[LookalikeSignal(), SafeBrowsingSignal(api_key="test-key")],


    )





    assert result["status"] == "REJECT", result


    assert any(s["name"] == "safe_browsing" and s["status"] == "flagged" for s in result["signals"])








if __name__ == "__main__":


    raise SystemExit(pytest.main([__file__, "-q"]))


