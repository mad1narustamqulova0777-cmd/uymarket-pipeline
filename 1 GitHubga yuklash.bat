@echo off
cd /d "%~dp0"
where git >nul 2>nul || (echo Git o'rnatilmagan: https://git-scm.com/download/win & pause & exit /b)
echo github.com da yangi PUBLIC repository yarating (nomi: uymarket-pipeline, README qo'shmang).
set /p REPO=Repository manzilini kiriting (https://github.com/LOGIN/uymarket-pipeline) :
if "%REPO:~-4%"==".git" set REPO=%REPO:~0,-4%
if "%REPO:~-1%"=="/" set REPO=%REPO:~0,-1%
git init -b main 2>nul
git config user.name >nul || git config user.name "Madina Rustamqulova"
git config user.email >nul || (set /p EMAIL=GitHub emailingiz: )
if defined EMAIL git config user.email "%EMAIL%"
git add .
git commit -m "UyMarket prediction pipeline"
git remote remove origin 2>nul
git remote add origin %REPO%.git
git push -u origin main || (echo Yuklash amalga oshmadi & pause & exit /b)
>.env echo GITHUB_REPO=%REPO%.git#main
echo.
echo Tayyor. Endi Docker kodni GitHubdan oladi. 2-faylni ishga tushiring.
pause
