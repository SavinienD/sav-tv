@echo off
rem Sav TV : installer Sav TV sur une tele sans fenetre (repli du raccourci du meme nom).
rem Le code est dans <donnees>\pc\installer_tele.py (mis a jour avec Sav TV).
title Sav TV - installer Sav TV sur une tele
set "PY=%~dp0python\python.exe"
if not exist "%PY%" set "PY=%ProgramFiles%\Sav TV\python\python.exe"
if not exist "%PY%" (
  echo Sav TV n'est pas installe sur ce PC : Python de Sav TV introuvable.
  pause
  exit /b 1
)
"%PY%" -X utf8 -m installer_tele %*
