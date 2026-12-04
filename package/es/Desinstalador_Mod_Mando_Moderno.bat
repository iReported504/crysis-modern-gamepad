@echo off
rem =====================================================================
rem  Uninstaller for the "Mando Moderno" mod for Crysis (Spanish version;
rem  the English version is called "Modern Gamepad")
rem  MandoModerno-Uninstaller (marker: lets the other uninstaller recognize this file)
rem  (it does NOT uninstall the game: it only removes the controller mod)
rem  Deletes every file of the mod (only those carrying its marker) and
rem  restores the original controls saved in the game profile.
rem  The messages are in Spanish because this is the Spanish version.
rem =====================================================================
setlocal EnableExtensions DisableDelayedExpansion
title Desinstalador del Mod de mando "Mando Moderno" - Crysis
cd /d "%~dp0"

echo ==============================================================
echo   Desinstalador del Mod de mando "Mando Moderno" para Crysis
echo.
echo   Esto NO desinstala Crysis: solo quita el mod de mando.
echo ==============================================================
echo.

rem --- 1. This file must be in the Crysis folder
if not exist "Game\" goto :no_crysis
if exist "Bin64\Crysis.exe" goto :is_crysis
if exist "Bin32\Crysis.exe" goto :is_crysis
:no_crysis
echo No encuentro Crysis en esta carpeta:
echo   %~dp0
echo.
echo Este archivo tiene que estar en la carpeta de Crysis
echo (la que contiene Bin32, Bin64 y Game).
echo.
pause
exit /b 1

:is_crysis
rem --- 2. The game must be closed
tasklist /fi "imagename eq Crysis.exe" 2>nul | find /i "Crysis.exe" >nul && goto :running
tasklist /fi "imagename eq Crysis64.exe" 2>nul | find /i "Crysis64.exe" >nul && goto :running
goto :closed
:running
echo Crysis esta abierto. Cierralo y vuelve a ejecutar este archivo.
echo.
pause
exit /b 1

:closed
rem --- 3. Documents folder (it may be in OneDrive)
set "DOCS="
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('MyDocuments')" 2^>nul`) do set "DOCS=%%D"
if not defined DOCS set "DOCS=%USERPROFILE%\Documents"
if defined MM_TEST_DOCS set "DOCS=%MM_TEST_DOCS%"
set "PROFILES=%DOCS%\My Games\Crysis\Profiles"

echo Se borraran los archivos del mod de esta carpeta:
echo   %~dp0
echo y se restauraran los controles originales del juego.
echo Los archivos del juego y tus partidas guardadas no se tocan.
echo.
if defined MM_TEST_NO_PROMPT goto :uninstall
choice /c SN /n /m "Desinstalar el mod? (S = si, N = no): "
if errorlevel 2 goto :cancelled

:uninstall
echo.
set "ERRORS=0"
call :delete_if_marked "Game\ZZ_MandoModerno.pak" "MandoModerno.txt"
call :delete_if_marked "Game\Localized\Spanish2.pak" "MandoModerno.txt"
call :delete_if_marked "Game\Localized\English2.pak" "MandoModerno.txt"
call :delete_if_marked "Bin64\xinput1_3.dll" "MandoModerno-"
call :delete_if_marked "Bin32\xinput1_3.dll" "MandoModerno-"
call :delete_if_marked "MandoModerno.ini" "[MandoModerno]"
call :delete_if_marked "Game\MandoModerno_options.cfg" "MandoModerno"
rem Same file under its old name (older versions of the mod)
call :delete_if_marked "Game\MandoModerno_opciones.cfg" "MandoModerno"
call :delete_if_marked "autoexec.cfg" "MandoModerno"
call :delete "MandoModerno_LEEME.txt"
call :delete "ModernGamepad_README.txt"
call :delete "MandoModerno_README.txt"
rem Uninstaller of the English version and the ones from older versions
call :delete_if_marked "Uninstall_Modern_Gamepad_Mod.bat" "MandoModerno-"
call :delete_if_marked "Uninstall_Mod_Mando_Moderno.bat" "Mando Moderno"
call :delete_if_marked "MandoModerno_Desinstalar.bat" "Mando Moderno"

rem --- 4. Controls that the mod saved in the profile
if exist "%PROFILES%\" for /d %%P in ("%PROFILES%\*") do call :profile "%%~fP"

echo.
if not "%ERRORS%"=="0" goto :with_errors
echo Listo: el mod de mando se ha desinstalado por completo.
echo La proxima vez que abras Crysis tendra los controles originales.
echo (Este desinstalador tambien se borra a si mismo.)
echo.
if defined MM_TEST_NO_PROMPT goto :self_delete
pause
:self_delete
(goto) 2>nul & del "%~f0"

:with_errors
echo Algunos archivos no se pudieron borrar (mira los mensajes de arriba).
echo Prueba a ejecutar este archivo como administrador
echo (clic derecho - Ejecutar como administrador).
echo.
if not defined MM_TEST_NO_PROMPT pause
exit /b 1

:cancelled
echo.
echo Cancelado. No se ha cambiado nada.
echo.
pause
exit /b 0

rem ---------------------------------------------------------------------
rem Deletes %1 only if it contains the text %2 (the mod marker)
:delete_if_marked
if not exist "%~1" goto :eof
findstr /m /l /c:"%~2" "%~1" >nul 2>&1
if errorlevel 1 (
    echo   [no se toca] %~1 - no es del mod
    goto :eof
)
goto :delete_now

rem Deletes %1 without checking the marker (files with the mod's own name)
:delete
if not exist "%~1" goto :eof
:delete_now
del /f /q "%~1" >nul 2>&1
if exist "%~1" (
    echo   [ERROR] no se pudo borrar %~1
    set /a ERRORS+=1
) else (
    echo   [borrado] %~1
)
goto :eof

rem Restores the controls of a profile if the mod saved them
rem (the original game uses version="20"; the mod uses 21 or higher)
:profile
set "AM=%~1\actionmaps.xml"
if not exist "%AM%" goto :eof
findstr /r /c:"version=\"2[1-9]\"" "%AM%" >nul 2>&1
if errorlevel 1 goto :eof
del /f /q "%AM%" >nul 2>&1
if exist "%AM%" (
    echo   [ERROR] no se pudieron restaurar los controles del perfil %~nx1
    set /a ERRORS+=1
) else (
    echo   [restaurado] controles originales en el perfil %~nx1
)
goto :eof
