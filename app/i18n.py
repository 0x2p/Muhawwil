"""Localize app copy at output boundaries. User content stays untouched."""
from functools import lru_cache
import json
from pathlib import Path
import re

from . import settings

ARABIC = re.compile(r'[\u0600-\u06ff]')
CATALOG = Path(__file__).resolve().parents[1] / 'public' / 'locales' / 'en.json'


@lru_cache(maxsize=1)
def catalog():
    return json.loads(CATALOG.read_text(encoding='utf-8'))


def language():
    return settings.load()['language']


def translate(text, locale):
    if locale != 'en' or not isinstance(text, str) or not ARABIC.search(text):
        return text
    value = text.strip()
    messages = catalog()
    if value in messages:
        return messages[value]
    match = re.fullmatch(r'حدّد ملف أو مجلد، ثم اضغط مطولًا على (.+) لإظهار القائمة\.', value)
    if match:
        return f'Select a file or folder, then hold {match[1]} to open the menu.'
    match = re.fullmatch(r'جارٍ التحويل إلى (.+)', value)
    if match:
        return f'Converting to {match[1]}'
    match = re.fullmatch(r'قيمة (.+) (خارج النطاق المسموح\.|غير صالحة\.)', value)
    if match:
        field = messages.get(match[1], match[1])
        return f"Value for {field} {messages[match[2]]}"
    for suffix in (': حجمه أقل من الحجم المستهدف؛ بقي كما هو.', ': ما صغر حجمه أكثر؛ احتفظنا بنسخة مطابقة للأصل.'):
        if value.endswith(suffix):
            return value[:-len(suffix)] + messages[suffix]
    match = re.fullmatch(r'(?P<file>.+?): (?P<before>[\d.]+) (?:KB|MB) → (?P<after>[\d.]+) (?P<unit>KB|MB) · (?:توفير (?P<savings>[\d.]+)%|زيادة (?P<increase>[\d.]+)% بسبب الأبعاد المطلوبة)\.? ?(?:الصيغة الناتجة (?P<format>[A-Z0-9]+)\.)?', value)
    if match:
        part = match.groupdict()
        change = f"Savings: {part['savings']}%" if part['savings'] else f"Increase: {part['increase']}% due to the requested dimensions"
        extra = f" Output format: {part['format']}." if part['format'] else ''
        return f"{part['file']}: {part['before']} {part['unit']} → {part['after']} {part['unit']} · {change}.{extra}"
    return text


def localize_payload(value, locale):
    if locale != 'en':
        return value
    if isinstance(value, list):
        return [localize_payload(item, locale) for item in value]
    if not isinstance(value, dict):
        return value
    output = {}
    for key, item in value.items():
        if key in ('label', 'description', 'message', 'error', 'requirement'):
            output[key] = translate(item, locale)
        elif key == 'name' and 'requirement' in value:
            output[key] = translate(item, locale)
        elif key == 'notes' and isinstance(item, list):
            output[key] = [translate(note, locale) for note in item]
        elif key in ('tools', 'groups', 'optional', 'jobs', 'settings'):
            output[key] = localize_payload(item, locale)
        else:
            output[key] = item
    return output


def english_page(html):
    return html.replace('<html lang="ar" dir="rtl">', '<html lang="en" dir="ltr">').replace(
        '<script src="/i18n.js" defer></script>',
        '<script src="/locales/en.js" defer></script><script src="/i18n.js" defer></script>')
