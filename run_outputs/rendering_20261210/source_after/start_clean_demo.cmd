@echo off
setlocal
cd /d "%~dp0code"
"C:\Users\hongji\anaconda3\envs\cg_tree\python.exe" -m cg_tree.viewer --scene open --seed 42 --results "..\run_outputs\final_20261209" --presentation --focus M2 --leaf-density 7 --hide-panel --studio
if errorlevel 1 pause
