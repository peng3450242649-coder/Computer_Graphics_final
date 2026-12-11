@echo off
setlocal
cd /d "%~dp0code"
"C:\Users\hongji\anaconda3\envs\cg_tree\python.exe" -m cg_tree.demo_tour
if errorlevel 1 pause
