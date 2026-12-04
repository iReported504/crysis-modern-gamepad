@echo off
rem Builds the controller filter (xinput1_3.dll) for 64-bit and 32-bit and runs the tests.
rem Requires Visual Studio 2022 with the C++ tools (MSVC) and the Windows SDK.
setlocal EnableExtensions
cd /d "%~dp0"

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (
    echo Could not find Visual Studio with the C++ tools.
    exit /b 1
)

call :build x64 || exit /b 1
call :build x86 || exit /b 1
echo.
echo Build succeeded: build\x64\xinput1_3.dll and build\x86\xinput1_3.dll
exit /b 0

:build
setlocal
echo.
echo === %1 ===
call "%VSDIR%\VC\Auxiliary\Build\vcvarsall.bat" %1 >nul 2>&1 || exit /b 1
set "OUT=build\%1"
if not exist "%OUT%" mkdir "%OUT%"
rc /nologo /fo "%OUT%\xinput_filter.res" xinput_filter.rc || exit /b 1
cl /nologo /O2 /W4 /WX /MT /GS /LD /Fo"%OUT%\\" xinput_filter.c "%OUT%\xinput_filter.res" /link /DEF:xinput1_3.def /OUT:"%OUT%\xinput1_3.dll" /IMPLIB:"%OUT%\xinput1_3.lib" /DYNAMICBASE /NXCOMPAT kernel32.lib || exit /b 1
cl /nologo /O2 /W4 /WX /MT /Fo"%OUT%\\" test_logic.c /Fe"%OUT%\test_logic.exe" || exit /b 1
"%OUT%\test_logic.exe" || exit /b 1
endlocal & exit /b 0
