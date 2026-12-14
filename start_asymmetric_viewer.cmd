@echo off
setlocal
pushd "%~dp0code" || exit /b 1
call launch.cmd cg_tree.viewer --results "..\run_outputs\asymmetric_20261210" --scene offset-walls --seed 200 --presentation %*
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" pause
exit /b %rc%
