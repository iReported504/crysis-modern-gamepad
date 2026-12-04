@echo off
rem =====================================================================
rem  Uninstaller for the "Modern Gamepad" mod for Crysis ("Mando Moderno" in Spanish)
rem  MandoModerno-Uninstaller (marker: lets the other uninstaller recognize this file)
rem  (it does NOT uninstall the game: it only removes the controller mod)
rem  Deletes every file of the mod (only those carrying its marker) and
rem  restores the original controls saved in the game profile.
rem =====================================================================
setlocal EnableExtensions DisableDelayedExpansion
title Uninstaller for the "Modern Gamepad" mod - Crysis
cd /d "%~dp0"

echo ==============================================================
echo   Uninstaller for the "Modern Gamepad" mod for Crysis
echo.
echo   This does NOT uninstall Crysis: it only removes the controller mod.
echo ==============================================================
echo.

rem --- 1. This file must be in the Crysis folder
if not exist "Game\" goto :no_crysis
if exist "Bin64\Crysis.exe" goto :is_crysis
if exist "Bin32\Crysis.exe" goto :is_crysis
:no_crysis
echo Crysis was not found in this folder:
echo   %~dp0
echo.
echo This file must be in the Crysis folder
echo (the one that contains Bin32, Bin64 and Game).
echo.
pause
exit /b 1

:is_crysis
rem --- 2. The game must be closed
tasklist /fi "imagename eq Crysis.exe" 2>nul | find /i "Crysis.exe" >nul && goto :running
tasklist /fi "imagename eq Crysis64.exe" 2>nul | find /i "Crysis64.exe" >nul && goto :running
goto :closed
:running
echo Crysis is running. Close it and run this file again.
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

echo The mod files will be deleted from this folder:
echo   %~dp0
echo and the original game controls will be restored.
echo Game files and your saved games are not touched.
echo.
if defined MM_TEST_NO_PROMPT goto :uninstall
choice /c YN /n /m "Uninstall the mod? (Y = yes, N = no): "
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
rem Uninstaller of the Spanish version and the ones from older versions
call :delete_if_marked "Desinstalador_Mod_Mando_Moderno.bat" "MandoModerno-"
call :delete_if_marked "Uninstall_Mod_Mando_Moderno.bat" "Mando Moderno"
call :delete_if_marked "MandoModerno_Desinstalar.bat" "Mando Moderno"

rem --- 4. Controls that the mod saved in the profile
if exist "%PROFILES%\" for /d %%P in ("%PROFILES%\*") do call :profile "%%~fP"

echo.
if not "%ERRORS%"=="0" goto :with_errors
echo Done: the controller mod has been completely uninstalled.
echo The next time you start Crysis it will have the original controls.
echo (This uninstaller also deletes itself.)
echo.
if defined MM_TEST_NO_PROMPT goto :self_delete
pause
:self_delete
(goto) 2>nul & del "%~f0"

:with_errors
echo Some files could not be deleted (see the messages above).
echo Try running this file as administrator
echo (right click - Run as administrator).
echo.
if not defined MM_TEST_NO_PROMPT pause
exit /b 1

:cancelled
echo.
echo Cancelled. Nothing has been changed.
echo.
pause
exit /b 0

rem ---------------------------------------------------------------------
rem Deletes %1 only if it contains the text %2 (the mod marker)
:delete_if_marked
if not exist "%~1" goto :eof
findstr /m /l /c:"%~2" "%~1" >nul 2>&1
if errorlevel 1 (
    echo   [not touched] %~1 - not part of the mod
    goto :eof
)
goto :delete_now

rem Deletes %1 without checking the marker (files with the mod's own name)
:delete
if not exist "%~1" goto :eof
:delete_now
del /f /q "%~1" >nul 2>&1
if exist "%~1" (
    echo   [ERROR] could not delete %~1
    set /a ERRORS+=1
) else (
    echo   [deleted] %~1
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
    echo   [ERROR] could not restore the controls of profile %~nx1
    set /a ERRORS+=1
) else (
    echo   [restored] original controls in profile %~nx1
)
goto :eof
