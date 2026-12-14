@echo off
setlocal
pushd "%~dp0code" || exit /b 1
call launch.cmd cg_tree.viewer --scene narrow --seed 42 --results "..\run_outputs\final_20261209" --presentation %*
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" pause
exit /b %rc%
