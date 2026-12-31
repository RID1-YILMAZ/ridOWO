# ridOWO Multi-Language (i18n) Guide

## Core Rules (for every future feature)
1. English (en) is the main/default language. Always define every new key in utils/locales/en.json first.
2. Zero hardcoded user-facing strings. Never write raw English or Turkish messages in Python, HTML, JS, or webhooks. Always use:
   - Python: from utils.i18n import t -> t("section.key", param=value)
   - Web templates (Jinja2): {{ t("web.key") }}
3. 100% parity for tr.json. When tr is selected, no English string should appear anywhere. Keep every key in utils/locales/tr.json synced with utils/locales/en.json.
4. Verify missing keys anytime:
   python3 -c "from utils.i18n import missing_keys; print(missing_keys('tr'))"

## How to Add a New Language (e.g., German de)
1. Copy utils/locales/en.json to utils/locales/de.json.
2. Update _meta (code, name, native_name).
3. Translate all string values (keep {placeholder} names unchanged).
4. Done! utils/i18n.py auto-discovers any *.json file in this folder. No code changes required.
