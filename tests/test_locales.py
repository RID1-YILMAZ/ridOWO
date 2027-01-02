from utils.i18n import available_codes, missing_keys


def test_locales_complete_and_in_sync():
    codes = available_codes()
    assert "en" in codes
    assert "tr" in codes
    for code in codes:
        if code == "en":
            continue
        assert missing_keys(code) == [], f"Locale '{code}' is missing keys from en.json"
