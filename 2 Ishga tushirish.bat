@echo off
cd /d "%~dp0"
docker info >nul 2>nul || (echo Docker Desktop ni ishga tushiring va qayta urinib koring & pause & exit /b)
type .env 2>nul || echo GITHUB_REPO sozlanmagan: kod shu papkadan olinadi
docker compose up -d --build || (echo Xatolik yuz berdi & pause & exit /b)
echo.
echo Superset 2-3 daqiqada tayyor boladi...
docker compose logs -f superset-setup
start http://localhost:8088/superset/dashboard/1/
echo Login: admin   Parol: admin
pause
