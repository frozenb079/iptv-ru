@echo off
chcp 65001 >nul
rem Проверяет все каналы с этого ПК (из РФ видно федеральные), пересобирает ru-best.m3u и пушит, если он изменился.
cd /d "%~dp0"
git checkout -- ru-best.m3u
git pull --rebase --quiet || goto fail
python build.py || goto fail
git add ru-best.m3u
git diff --cached --quiet && (echo Плейлист не изменился.) && goto done
git -c user.name=frozenb079 -c user.email=frozenb079@users.noreply.github.com commit -m "Обновить плейлист с ПК" || goto fail
git push || goto fail
echo Готово: плейлист закоммичен и отправлен на GitHub.
goto done
:fail
echo ОШИБКА, см. выше.
:done
pause
