@echo off
setlocal
cd /d "%~dp0code"
"C:\Users\hongji\anaconda3\envs\cg_tree\python.exe" -m cg_tree.viewer --scene narrow --seed 42 --results "..\run_outputs\final_20261209" --presentation
if errorlevel 1 pause
