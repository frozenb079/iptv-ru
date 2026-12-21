# Русские каналы IPTV · Russian IPTV channels

[Русский](#русский) · [English](#english)

## Русский

Плейлист бесплатных русскоязычных телеканалов: около 300 каналов, по одной лучшей рабочей ссылке на каждый, группы на русском («Федеральные», «Новости», «Кино», «Познавательные», «Детские» и др.).

**Ссылка на плейлист:**

```
https://frozenb079.github.io/iptv-ru/ru-best.m3u
```

Вставьте её в любой IPTV-плеер (IPTV Pro, OTT Navigator, TiviMate, VLC, Kodi) как плейлист по ссылке. Плейлист обновляется автоматически каждый день, плеер подтянет изменения сам.

### Если каналы не работают у вас

Каналы проверяются с сервера GitHub, а часть российских каналов открывается только из России. Поэтому можно собрать плейлист у себя: скрипт проверит каждую ссылку с вашего компьютера и оставит те, что работают именно у вас.

1. Установите [Python](https://www.python.org/downloads/) 3.10 или новее (при установке отметьте «Add Python to PATH»).
2. Скачайте репозиторий: зелёная кнопка **Code → Download ZIP**, распакуйте.
3. Запустите `update.bat` (Windows). На других системах: `python build.py`.

Через пару минут рядом появится свежий `ru-best.m3u` — откройте его в плеере. Ваш запуск ничего не меняет в этом репозитории.

### Как это устроено

- Ссылки берутся из открытых каталогов бесплатных каналов [iptv-org](https://github.com/iptv-org/iptv) и [Free-TV](https://github.com/Free-TV/IPTV) плюс официальные потоки федеральных каналов (Россия 1, НТВ, Звезда, Мир и др.).
- Каждая ссылка проверяется; для канала остаётся лучшая рабочая, по разрешению.
- Репозиторий не хранит и не транслирует видео — только список ссылок на публично доступные потоки.

Самопроверка скрипта: `python build.py --test`.

## English

A playlist of free Russian-language TV channels: about 300 channels, one best working stream per channel, grouped in Russian ("Федеральные" = federal, "Новости" = news, "Кино" = movies, "Познавательные" = documentary, "Детские" = kids, etc.).

**Playlist URL:**

```
https://frozenb079.github.io/iptv-ru/ru-best.m3u
```

Add it to any IPTV player (IPTV Pro, OTT Navigator, TiviMate, VLC, Kodi) as a playlist URL. It is rebuilt automatically every day, and the player picks up changes by itself.

### If channels don't work for you

Streams are checked from a GitHub server, and some Russian channels only open from Russia. You can build the playlist yourself: the script checks every stream from your computer and keeps the ones that work for you.

1. Install [Python](https://www.python.org/downloads/) 3.10 or newer (tick "Add Python to PATH" in the installer).
2. Download the repository: green **Code → Download ZIP** button, then unzip.
3. Run `update.bat` (Windows). On other systems: `python build.py`.

In a couple of minutes a fresh `ru-best.m3u` appears next to it; open it in your player. Your run changes nothing in this repository.

### How it works

- Streams come from the open catalogs of free channels [iptv-org](https://github.com/iptv-org/iptv) and [Free-TV](https://github.com/Free-TV/IPTV), plus official federal channel streams (Russia 1, NTV, Zvezda, Mir and others).
- Every stream is checked; each channel keeps its best working stream by resolution.
- This repository does not host or broadcast video, only a list of links to publicly available streams.

Script self-test: `python build.py --test`.
