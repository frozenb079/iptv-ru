"""Собирает ru-best.m3u: все русские каналы из iptv-org, по одному лучшему живому потоку на канал.

Запуск: python build.py  (stdlib, Python 3.10+). Самопроверка: python build.py --test
"""
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SOURCES = [
    "https://iptv-org.github.io/iptv/countries/ru.m3u",
    "https://iptv-org.github.io/iptv/languages/rus.m3u",
]
OUT = Path(__file__).with_name("ru-best.m3u")
# Официальные потоки каналов, открытые для всех. Доступны только из РФ, поэтому включаются без проверки
# (сборка идёт на зарубежном сервере GitHub). Первый, ТНТ, СТС, РЕН и др. идут через одноразовые сессии
# «Витрины» — постоянной ссылки у них нет. Проверено с российского IP 2026-12-21.
FEDERAL = """
#EXTINF:-1 tvg-id="Russia1.ru" tvg-logo="https://i.imgur.com/Osd2JHL.png" group-title="Federal",Россия 1 (1080p)
https://live.smotrim.ru/vgtrk/0/russia1-hd/index.m3u8
#EXTINF:-1 tvg-id="NTV.ru" tvg-logo="https://i.imgur.com/9r1BKzK.png" group-title="Federal",НТВ (1080p)
#EXTVLCOPT:http-user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36
https://cdn.ntv.ru/ntv0/playlist.m3u8
#EXTINF:-1 tvg-id="RussiaK.ru" tvg-logo="https://upload.wikimedia.org/wikipedia/commons/thumb/4/45/Russia-Cultura.svg/960px-Russia-Cultura.svg.png" group-title="Federal",Россия К (1080p)
https://live.smotrim.ru/vgtrk/0/kultura-hd/index.m3u8
#EXTINF:-1 tvg-id="Russia24.ru" tvg-logo="https://upload.wikimedia.org/wikipedia/commons/thumb/6/66/Rossiya-24_Logo.svg/960px-Rossiya-24_Logo.svg.png" group-title="Federal",Россия 24 (1080p)
https://live.smotrim.ru/vgtrk/0/russia24-hd/index.m3u8
#EXTINF:-1 tvg-id="Zvezda.ru" tvg-logo="https://i.imgur.com/4PAcpfM.png" group-title="Federal",Звезда (1080p)
https://tvchannelstream1.tvzvezda.ru/cdn/tvzvezda/playlist.m3u8
#EXTINF:-1 tvg-id="Mir.ru" tvg-logo="https://i.imgur.com/AqWaJT8.png" group-title="Federal",Мир (1080p)
http://hls.mirtv.cdnvideo.ru/mirtv-parampublish/mirtv_2500/playlist.m3u8
#EXTINF:-1 tvg-id="Mir24.ru" tvg-logo="https://i.imgur.com/dj9c8Yd.png" group-title="Federal",Мир 24 (1080p)
http://hls.mirtv.cdnvideo.ru/mirtv-parampublish/mir24_2500/playlist.m3u8
"""
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"


def fetch(url, headers=None, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(256_000).decode("utf-8", "replace")


def parse(text):
    """-> [{extinf, opts, url, key, height}]"""
    entries, cur = [], None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF"):
            cur = {"extinf": line, "opts": []}
        elif cur and line.startswith("#EXTVLCOPT"):
            cur["opts"].append(line)
        elif cur and line and not line.startswith("#"):
            name = line_name(cur["extinf"])
            tid = re.search(r'tvg-id="([^"@]*)', cur["extinf"])
            cur["url"] = line
            cur["key"] = (tid and tid.group(1).lower()) or re.sub(r"\(.*?\)|\[.*?\]|\W", "", name.lower())
            h = re.search(r"\((\d{3,4})[pi]\)", cur["extinf"])
            cur["height"] = int(h.group(1)) if h else 0
            entries.append(cur)
            cur = None
    return entries


def line_name(extinf):
    return extinf.rsplit(",", 1)[-1]


def opts_headers(opts):
    h = {}
    for o in opts:
        k, _, v = o.removeprefix("#EXTVLCOPT:").partition("=")
        if k == "http-user-agent":
            h["User-Agent"] = v
        elif k == "http-referrer":
            h["Referer"] = v
    return h


def max_height(playlist):
    """Высота лучшего варианта из master-плейлиста HLS, 0 если вариантов нет."""
    return max((int(h) for h in re.findall(r"RESOLUTION=\d+x(\d+)", playlist)), default=0)


def probe(e):
    """Живой ли поток; уточняет реальное разрешение по master-плейлисту."""
    if not e["url"].startswith("http"):
        return None
    try:
        body = fetch(e["url"], opts_headers(e["opts"]))
    except Exception:
        return None
    if ".m3u8" in e["url"] or body.lstrip().startswith("#EXTM3U"):
        if "#EXT" not in body:
            return None
        e["height"] = max_height(body) or e["height"]
    return e


def pick_best(entries):
    best = {}
    for e in entries:
        cur = best.get(e["key"])
        rank = lambda x: (x.get("fixed", False), x["height"], "+" not in line_name(x["extinf"]))  # при равном качестве — без сдвига времени
        if cur is None or rank(e) > rank(cur):
            best[e["key"]] = e
    return sorted(best.values(), key=lambda e: line_name(e["extinf"]).lower())


# Порядок = порядок групп в IPTV Pro; неизвестные категории уходят в «Разное».
GROUPS = {
    "Federal": "Федеральные",
    "General": "Общие", "News": "Новости", "Sports": "Спорт", "Movies": "Кино", "Series": "Сериалы",
    "Entertainment": "Развлекательные", "Comedy": "Развлекательные", "Kids": "Детские",
    "Animation": "Детские", "Family": "Детские", "Documentary": "Познавательные",
    "Culture": "Познавательные", "Travel": "Познавательные", "Outdoor": "Познавательные",
    "Science": "Познавательные", "Education": "Познавательные", "Lifestyle": "Познавательные",
    "Cooking": "Познавательные", "Music": "Музыка", "Classic": "Кино", "Business": "Новости",
    "Legislative": "Новости", "Religious": "Религия", "Shop": "Магазины",
}
ORDER = list(dict.fromkeys([*GROUPS.values(), "Разное"]))


def adapt(e):
    """EXTINF под IPTV Pro: одна русская группа, имя без «(1080p)», «[Geo-blocked]»."""
    cat = re.search(r'group-title="([^";]*)', e["extinf"])
    group = GROUPS.get(cat and cat.group(1), "Разное")
    attrs, _, name = e["extinf"].rpartition(",")
    attrs = re.sub(r'\s*group-title="[^"]*"', "", attrs)
    name = re.sub(r"\s*(\(\d{3,4}[pi]\)|\[[^\]]*\])", "", name).strip()
    return group, f'{attrs} group-title="{group}",{name}'


def render(entries):
    rows = sorted(((*adapt(e), e) for e in entries), key=lambda r: (ORDER.index(r[0]), r[2].get("n", 0), r[1].rpartition(",")[2].lower()))
    out = ["#EXTM3U"]
    for _, extinf, e in rows:
        out += [extinf, *e["opts"], e["url"]]
    return "\n".join(out) + "\n"


def main():
    raw, seen = [], set()
    for src in SOURCES:
        for e in parse(fetch(src, timeout=30)):
            if e["url"] not in seen:
                seen.add(e["url"])
                raw.append(e)
    with ThreadPoolExecutor(64) as pool:
        alive = [e for e in pool.map(probe, raw) if e]
    fixed = [{**e, "fixed": True, "n": i} for i, e in enumerate(parse(FEDERAL))]
    if not os.environ.get("GITHUB_ACTIONS"):  # с ПК в РФ федеральные проверяемы: мёртвые выкидываем
        with ThreadPoolExecutor(len(fixed)) as pool:
            checked = list(pool.map(probe, fixed))
        print("Федеральные:", ", ".join(f"{line_name(e['extinf'])} {'OK' if c else 'НЕТ'}" for e, c in zip(fixed, checked)))
        fixed = [e for e in checked if e]
    best = pick_best(alive + fixed)
    if len(best) - len(fixed) < 50:  # источник или сеть легли: не затираем рабочий плейлист пустым
        sys.exit(f"Слишком мало живых каналов ({len(best)}), {OUT.name} не изменён")
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(render(best), encoding="utf-8", newline="\n")  # без CRLF на Windows: иначе diff на весь файл
    tmp.replace(OUT)
    hd = sum(e["height"] >= 720 for e in best)
    print(f"Потоков: {len(raw)}, живых: {len(alive)}, каналов: {len(best)} (HD: {hd}) -> {OUT}")


def selftest():
    src = """#EXTM3U
#EXTINF:-1 tvg-id="Perviy.ru@SD",Первый (576p)
http://a/sd.m3u8
#EXTINF:-1 tvg-id="Perviy.ru@HD",Первый HD (1080p)
#EXTVLCOPT:http-referrer=https://r/
http://a/hd.m3u8
#EXTINF:-1 tvg-id="Perviy.ru@Plus4",Первый +4 (1080p)
http://a/p4.m3u8
#EXTINF:-1 tvg-id="",Без ID (720p)
http://b/x.m3u8
"""
    es = parse(src)
    assert [e["key"] for e in es] == ["perviy.ru", "perviy.ru", "perviy.ru", "безid"]
    assert opts_headers(es[1]["opts"]) == {"Referer": "https://r/"}
    fed = [{**e, "fixed": True} for e in parse(FEDERAL)]
    assert len(fed) == 7 and fed[1]["opts"] and adapt(fed[0])[0] == "Федеральные"
    sd_ntv = {"extinf": '#EXTINF:-1 tvg-id="NTV.ru@HD",NTV (4320p)', "opts": [], "url": "u", "key": "ntv.ru", "height": 4320}
    assert pick_best([sd_ntv, fed[1]])[0]["url"] == "https://cdn.ntv.ru/ntv0/playlist.m3u8"
    best = pick_best(es)
    assert len(best) == 2 and best[1]["url"] == "http://a/hd.m3u8"
    assert "#EXTVLCOPT:http-referrer=https://r/\nhttp://a/hd.m3u8" in render(best)
    assert adapt({"extinf": '#EXTINF:-1 tvg-id="x" group-title="Business;News",100% NEWS (576p) [Geo-blocked]'}) == (
        "Новости", '#EXTINF:-1 tvg-id="x" group-title="Новости",100% NEWS')
    assert adapt({"extinf": "#EXTINF:-1,Без группы"})[0] == "Разное"
    assert max_height("#EXT-X-STREAM-INF:RESOLUTION=1280x720\na\n#EXT-X-STREAM-INF:RESOLUTION=1920x1080\nb") == 1080
    print("selftest ok")


if __name__ == "__main__":
    selftest() if "--test" in sys.argv else main()
