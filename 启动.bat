@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "VQ_PYTHON=py -3"
%VQ_PYTHON% -c "import sys; raise SystemExit(sys.version_info < (3, 9))" >nul 2>&1 || set "VQ_PYTHON=python"
%VQ_PYTHON% -c "import sys; raise SystemExit(sys.version_info < (3, 9))" >nul 2>&1 || goto failed
%VQ_PYTHON% -m vibe_quant ui || goto failed
popd
exit /b 0

:failed
echo Startup failed. Use Python 3.9 or later and check the console message above.
popd
exit /b 1
