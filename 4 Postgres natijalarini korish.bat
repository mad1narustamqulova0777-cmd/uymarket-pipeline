@echo off
cd /d "%~dp0"
docker compose exec postgres psql -U uymarket -c "SELECT count(*) AS jami FROM predictions;" -c "SELECT vaqt::timestamp(0), kategoriya, hudud, bashorat_miqdor, bashorat_tushum FROM predictions ORDER BY vaqt DESC LIMIT 10;"
pause
