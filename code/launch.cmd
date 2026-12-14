@echo off
setlocal
rem Called by start_*.cmd with the code directory as the current directory.
if defined CG_TREE_PYTHON goto custom
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import numpy, PIL, polyscope" >nul 2>&1
    if not errorlevel 1 goto local
)
if defined CONDA_PREFIX if exist "%CONDA_PREFIX%\python.exe" (
    "%CONDA_PREFIX%\python.exe" -c "import numpy, PIL, polyscope" >nul 2>&1
    if not errorlevel 1 goto active
)
where conda >nul 2>&1
if not errorlevel 1 (
    call conda run -n cg_tree python -c "import numpy, PIL, polyscope" >nul 2>&1
    if not errorlevel 1 goto named
)
for %%D in ("%USERPROFILE%\anaconda3" "%USERPROFILE%\miniconda3" "%USERPROFILE%\miniforge3" "%USERPROFILE%\.conda" "%ProgramData%\anaconda3" "%ProgramData%\miniconda3") do (
    if exist "%%~D\envs\cg_tree\python.exe" (
        set "CG_TREE_PYTHON=%%~D\envs\cg_tree\python.exe"
        goto custom
    )
)
python -c "import numpy, PIL, polyscope" >nul 2>&1
if not errorlevel 1 goto system
echo Missing Python dependencies. In Anaconda Prompt, from the project root run:
echo   conda env create -f code/environment.yml
echo   conda activate cg_tree
echo Or set CG_TREE_PYTHON to the full path of your Python executable.
exit /b 1
:custom
if not exist "%CG_TREE_PYTHON%" (
    echo Invalid CG_TREE_PYTHON: "%CG_TREE_PYTHON%"
    exit /b 1
)
"%CG_TREE_PYTHON%" -m %*
exit /b %errorlevel%
:local
".venv\Scripts\python.exe" -m %*
exit /b %errorlevel%
:active
"%CONDA_PREFIX%\python.exe" -m %*
exit /b %errorlevel%
:named
call conda run --no-capture-output -n cg_tree python -m %*
exit /b %errorlevel%
:system
python -m %*
exit /b %errorlevel%
