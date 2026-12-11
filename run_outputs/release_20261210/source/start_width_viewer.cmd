@echo off
setlocal
cd /d "%~dp0code"
"C:\Users\hongji\anaconda3\envs\cg_tree\python.exe" -m cg_tree.viewer --scene corridor-0.60 --seed 12 --results "..\run_outputs\width_study_20261209"
if errorlevel 1 pause
