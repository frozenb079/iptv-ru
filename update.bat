@echo off
chcp 65001 >nul
rem Пересобирает ru-best.m3u, проверяя все каналы с этого ПК (из РФ видны федеральные).
rem У владельца (в .git\config есть iptv.publish=true) ещё и отправляет плейлист на GitHub.
rem У остальных — только локально: писать в репозиторий GitHub всё равно может лишь владелец.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
if not exist build.py (curl -fsSLo build.py https://raw.githubusercontent.com/frozenb079/iptv-ru/main/build.py || goto fail)
set PUBLISH=
for /f %%v in ('git config --get iptv.publish 2^>nul') do set PUBLISH=%%v
if not "%PUBLISH%"=="true" goto local

git checkout -- ru-best.m3u
git pull --rebase --quiet || goto fail
python build.py || goto fail
git add ru-best.m3u
git diff --cached --quiet && (echo Плейлист не изменился.) && goto done
git commit -m "Обновить плейлист с ПК" || goto fail
git push || goto fail
echo Готово: плейлист закоммичен и отправлен на GitHub.
goto done

:local
python build.py || goto fail
echo Готово: плейлист обновлён на этом ПК: %~dp0ru-best.m3u
goto done

:fail
echo ОШИБКА, см. выше. Нужен Python 3.10+ (python.org) и интернет.
:done
pause
