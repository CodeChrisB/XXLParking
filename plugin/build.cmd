@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d %~dp0
cl /nologo /std:c++20 /O2 /MT /EHsc /W3 /LD estate_inject.cpp /Fe:estate_inject.asi || exit /b 1
cl /nologo /std:c++20 /O2 /MT /EHsc /W3 /D_CRT_SECURE_NO_WARNINGS /DTEST estate_inject.cpp /Fe:estate_inject_test.exe || exit /b 1
del estate_inject.obj estate_inject.exp estate_inject.lib
.\estate_inject_test.exe "%LOCALAPPDATA%\VODKA\scripts\.data\parking_garage.json"
