@echo off
setlocal
for %%I in ("%~dp0..\..\..\..\..") do set "EXPERIMENT_REPO=%%~fI"
call "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
if errorlevel 1 exit /b 1
set "CMAKE_GENERATOR=Ninja"
"%EXPERIMENT_REPO%\.venv312\Scripts\python.exe" -m pip install -e "%~dp0." -v -Ccmake.define.CMAKE_TOOLCHAIN_FILE="%EXPERIMENT_REPO%\.tools\vcpkg\scripts\buildsystems\vcpkg.cmake" -Ccmake.define.VCPKG_TARGET_TRIPLET=x64-windows-static-md
exit /b %errorlevel%
