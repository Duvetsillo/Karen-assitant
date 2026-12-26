"""Tell the owner on WhatsApp about a few really cheap deals from a public feed.

Usage: ofertas.py dry | send
Fixed rules, no model: a wanted item under its ceiling, something free, or a published
price mistake. It reads the feed and nothing else: it never opens a shop, logs in or buys.
"""
import datetime, json, os, re, sys, urllib.request
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from zoneinfo import ZoneInfo

FOLDER = Path('/var/lib/karen/avisos')
ZONE = ZoneInfo('America/Santo_Domingo')
FEED = 'https://feeds.feedburner.com/SlickdealsnetFP'
LINK = re.compile(r'https://slickdeals\.net/f/\d+[\w-]*')
PRICE = re.compile(r'\$\s?(\d{1,3}(?:,\d{3})+|\d+)(\.\d{1,2})?')
MISTAKE = re.compile(r'\b(?:pric(?:e|ing) (?:error|mistake|glitch)|mispriced?)\b', re.I)
FREE = re.compile(r'^(?:[^:]{0,40}: )?free\b(?! (?:s&h|shipping|store pickup|pickup|delivery|trial))|\$0(?:\.00)?(?![\d.])', re.I)
SKIP = re.compile(r'\b(?:refurb\w*|renewed|case|cover|sticker|poster|toy|cable|mount|stand|adapter|screen protector)s?\b', re.I)
MAX_RUN, MAX_DAY = 2, 4
# (what it matches, ceiling in dollars). A private ofertas.json may replace the list.
WANTED = [
    (r'\b(?:tesla (?:m|p|v)\d+|quadro|rtx a?\d{4}|rx \d{4}|arc [ab]\d{3}|graphics card|gpu)\b', 200),
    (r'\b(?:[2-9]|1[0-9]|2[0-9])tb\b.*\b(?:ssd|nvme|hdd|hard drive)\b', 70),
    (r'\b(?:32|48|64|96|128)gb\b.*\b(?:ddr[45]|ram|memory)\b', 70),
    (r'\bryzen [579]\b.*\b(?:processor|cpu)\b', 110),
    (r'\b(?:mini pc|raspberry pi|thin client)\b', 90),
    (r'\b(?:2\.5g|10g|managed)\b.*\bswitch\b', 40),
    (r'\b(?:airpods|sony wh|sennheiser|headphones)\b', 40),
    (r'\b(?:ipad|iphone|apple watch)\b', 150),
    (r'\b(?:ps5|playstation 5|xbox series|nintendo switch|steam deck)\b.*\bconsole\b', 200),
    (r'\b(?:laptop|macbook|monitor)\b', 90),
]


def price(title):
    found = PRICE.search(title)
    return float(found[1].replace(',', '') + (found[2] or '')) if found else None


def reason(title, wanted=WANTED):
    """Say why this deal deserves a message, or None."""
    if MISTAKE.search(title):
        return 'posible error de precio'
    if FREE.search(title):
        return 'sale a $0'
    cost = price(title)
    if cost is None or SKIP.search(title) or re.search(r'\boff\b|/mo\b|per month', title, re.I):
        return None
    for pattern, ceiling in wanted:
        if re.search(pattern, title, re.I) and cost <= ceiling:
            return f'por debajo de ${ceiling}'
    return None


def read(raw):
    if len(raw) > 3_000_000 or b'<!DOCTYPE' in raw or b'<!ENTITY' in raw:
        raise ValueError('feed')
    for item in ElementTree.fromstring(raw).iter('item'):
        title = ' '.join((item.findtext('title') or '').split())[:180]
        link = LINK.match(item.findtext('link') or '')
        if title and link:
            yield re.search(r'\d+', link[0])[0], title, link[0]


def message(title, why, link):
    note = (' Si es un error, la tienda puede cancelar el pedido.' if 'error' in why or '$0' in why else '')
    return f'🔥 *Oferta* ({why})\n{title}\n{link}\n\nMira si envían a República Dominicana antes de pagar.{note}'


def deliver(items, now, sent, save, send, wanted=WANTED):
    """Send the new ones, cheapest first. Return how many failed."""
    if not 9 <= now.hour < 22:
        return 0
    today = sum(when.startswith(str(now.date())) for when in sent.values())
    new = [(price(title) or 0, key, title, why, link) for key, title, link in items if key not in sent and (why := reason(title, wanted))]
    failed = 0
    for _, key, title, why, link in sorted(new)[:max(0, min(MAX_RUN, MAX_DAY - today))]:
        if send(message(title, why, link)):
            sent[key] = now.isoformat(timespec='seconds')
            save(sent)
        else:
            failed += 1
    return failed


def main():
    request = urllib.request.Request(FEED, headers={'User-Agent': 'feed-reader/1.0'})
    with urllib.request.urlopen(request, timeout=20) as reply:
        items = list(read(reply.read(3_000_001)))
    private = FOLDER / 'ofertas.json'
    wanted = [tuple(rule) for rule in json.loads(private.read_text(encoding='utf-8'))] if private.exists() else WANTED
    if sys.argv[1] == 'dry':
        print(len(items), 'leídas')
        for _, title, link in items:
            if why := reason(title, wanted):
                print(message(title, why, link))
        return
    assert sys.argv[1] == 'send'
    import cumpleanos, fcntl
    with open(FOLDER / 'ofertas-cerrojo', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        file = FOLDER / 'ofertas-enviadas.json'
        sent = json.loads(file.read_text()) if file.exists() else {}

        def save(data):
            temporary = file.with_suffix('.tmp')
            temporary.write_text(json.dumps(dict(list(data.items())[-500:]), indent=1), encoding='utf-8')
            os.replace(temporary, file)
        raise SystemExit(bool(deliver(items, datetime.datetime.now(ZONE), sent, save, cumpleanos.enviar, wanted)))


if __name__ == '__main__':
    main()
