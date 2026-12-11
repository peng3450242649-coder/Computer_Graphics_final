@echo off
setlocal
cd /d "%~dp0code"
"C:\Users\hongji\anaconda3\envs\cg_tree\python.exe" -m cg_tree.viewer --results "..\run_outputs\asymmetric_20261210" --scene offset-walls --seed 200 --presentation
if errorlevel 1 pause
