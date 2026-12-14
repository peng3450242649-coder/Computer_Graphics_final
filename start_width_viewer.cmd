@echo off
setlocal
pushd "%~dp0code" || exit /b 1
call launch.cmd cg_tree.viewer --scene corridor-0.60 --seed 12 --results "..\run_outputs\width_study_20261209" %*
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" pause
exit /b %rc%
