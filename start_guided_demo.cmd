@echo off
setlocal
pushd "%~dp0code" || exit /b 1
call launch.cmd cg_tree.demo_tour %*
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" pause
exit /b %rc%
