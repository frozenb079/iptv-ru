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
# Второй открытый каталог: свои ссылки на Первый, СТС, ТНТ, РЕН и др. Берём только группу Russia;
# tvg-chno 1–21 там = общероссийские каналы (первый и второй мультиплексы + РЕН, Пятница и т.д.).
FREE_TV = "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8"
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


def fetch(url, headers=None, timeout=10, limit=256_000):  # limit: от потока хватит начала, каталог читаем целиком (-1)
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit).decode("utf-8", "replace")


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


def free_tv(entries):
    """-> (российские записи Free-TV, {key: tvg-chno общероссийских каналов})."""
    ru = [e for e in entries if 'group-title="Russia"' in e["extinf"]]
    fed = {}
    for e in ru:
        chno = re.search(r'tvg-chno="(\d+)"', e["extinf"])
        if chno and int(chno.group(1)) <= 21:
            fed.setdefault(e["key"], int(chno.group(1)))
        e["extinf"] = set_group(e["extinf"], "General")
    return ru, fed


def set_group(extinf, group):
    attrs, _, name = extinf.rpartition(",")
    attrs = re.sub(r'\s*group-title="[^"]*"', "", attrs)
    return f'{attrs} group-title="{group}",{name}'


def rank(e):
    return e.get("fixed", False), e["height"], "+" not in line_name(e["extinf"])  # при равном качестве — без сдвига времени


def pick_best(entries):
    best = {}
    for e in entries:
        if e["key"] not in best or rank(e) > rank(best[e["key"]]):
            best[e["key"]] = e
    by_url = {}  # один поток под разными tvg-id в разных каталогах — это один канал
    for e in sorted(best.values(), key=rank, reverse=True):
        by_url.setdefault(e["url"], e)
    return sorted(by_url.values(), key=lambda e: line_name(e["extinf"]).lower())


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
    cat = cat and cat.group(1)
    group = GROUPS.get(cat) or (cat if cat in ORDER else "Разное")  # уже русская группа — из прошлого плейлиста
    extinf = set_group(e["extinf"], group)
    attrs, _, name = extinf.rpartition(",")
    name = re.sub(r"\s*(\(\d{3,4}[pi]\)|\[[^\]]*\]|[\u24b6-\u24e9])", "", name).strip()  # Ⓢ Ⓖ Ⓨ — пометки Free-TV
    return group, f"{attrs},{name}"


def render(entries):
    rows = sorted(((*adapt(e), e) for e in entries), key=lambda r: (ORDER.index(r[0]), r[2].get("n", 0), r[1].rpartition(",")[2].lower()))
    out = ["#EXTM3U"]
    for _, extinf, e in rows:
        out += [extinf, *e["opts"], e["url"]]
    return "\n".join(out) + "\n"


def main():
    local = not os.environ.get("GITHUB_ACTIONS")
    raw, seen = [], set()
    ftv, fed = free_tv(parse(fetch(FREE_TV, timeout=30, limit=-1)))
    for e in [*ftv, *(e for src in SOURCES for e in parse(fetch(src, timeout=30, limit=-1)))]:
        if e["url"] not in seen:
            seen.add(e["url"])
            raw.append(e)
    fixed = [{**e, "fixed": True} for e in parse(FEDERAL)]
    for i, e in enumerate(fixed):
        fed.setdefault(e["key"], 30 + i)
    if local:  # с ПК в РФ официальные федеральные проверяемы; на GitHub (не РФ) берём их без проверки
        raw += fixed
    with ThreadPoolExecutor(64) as pool:
        alive = [e for e in pool.map(probe, raw) if e]
    if len(alive) < 50:  # источник или сеть легли: не затираем рабочий плейлист пустым
        sys.exit(f"Слишком мало живых потоков ({len(alive)}), {OUT.name} не изменён")
    best = pick_best(alive + ([] if local else fixed))
    if not local and OUT.exists():
        # С GitHub не видно каналов, закрытых для зарубежных IP: найденное с ПК не выкидываем.
        # Мёртвые из них уйдут при следующем запуске с ПК.
        keys = {e["key"] for e in best}
        best += [e for e in parse(OUT.read_text(encoding="utf-8")) if e["key"] not in keys]
    for e in best:
        if e["key"] in fed:
            e["extinf"], e["n"] = set_group(e["extinf"], "Federal"), fed[e["key"]]
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(render(best), encoding="utf-8", newline="\n")  # без CRLF на Windows: иначе diff на весь файл
    tmp.replace(OUT)
    hd = sum(e["height"] >= 720 for e in best)
    print(f"Потоков: {len(raw)}, живых: {len(alive)}, каналов: {len(best)} (HD: {hd}) -> {OUT}")
    found = sorted((e for e in best if e["key"] in fed), key=lambda e: e["n"])
    print(f"Федеральные ({len(found)}):", ", ".join(adapt(e)[1].rpartition(",")[2] for e in found))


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
    twin = {**fed[4], "key": "telekanalzvezda.ru", "fixed": False}
    assert [e["key"] for e in pick_best([twin, fed[4]])] == ["zvezda.ru"]
    assert "#EXTVLCOPT:http-referrer=https://r/\nhttp://a/hd.m3u8" in render(best)
    assert adapt({"extinf": '#EXTINF:-1 tvg-id="x" group-title="Business;News",100% NEWS (576p) [Geo-blocked]'}) == (
        "Новости", '#EXTINF:-1 tvg-id="x" group-title="Новости",100% NEWS')
    assert adapt({"extinf": "#EXTINF:-1,Без группы"})[0] == "Разное"
    assert max_height("#EXT-X-STREAM-INF:RESOLUTION=1280x720\na\n#EXT-X-STREAM-INF:RESOLUTION=1920x1080\nb") == 1080
    ftv, fedmap = free_tv(parse("""#EXTM3U
#EXTINF:-1 tvg-id="ChannelOne.ru" tvg-chno="1" group-title="Russia",Первый канал
https://x/1.mpd
#EXTINF:-1 tvg-id="Moskva24.ru" tvg-chno="44" group-title="Russia",Москва 24 Ⓢ
https://x/m24.m3u8
#EXTINF:-1 tvg-id="Rai1.it" tvg-chno="1" group-title="Italy",Rai 1
https://x/rai.m3u8
"""))
    assert [e["key"] for e in ftv] == ["channelone.ru", "moskva24.ru"] and fedmap == {"channelone.ru": 1}
    assert adapt(ftv[1]) == ("Общие", '#EXTINF:-1 tvg-id="Moskva24.ru" tvg-chno="44" group-title="Общие",Москва 24')
    again = parse(render(ftv))  # плейлист прошлого запуска читается обратно без потери групп
    assert [adapt(e)[0] for e in again] == ["Общие", "Общие"] and {e["key"] for e in again} == {"channelone.ru", "moskva24.ru"}
    print("selftest ok")


if __name__ == "__main__":
    selftest() if "--test" in sys.argv else main()
