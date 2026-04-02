@echo off
REM Test Runner Script for Windows - BharatMarket AI
REM Usage: .\scripts\run-tests.bat [unit|integration|slow|all|help]

setlocal enabledelayedexpansion

REM Python command
set PYTHON=py -3.12

echo ========================================
echo   BharatMarket AI Test Runner
echo ========================================
echo.

REM Default command
if "%~1"=="" set COMMAND=unit
if not "%~1"=="" set COMMAND=%~1

REM Process command
if "%COMMAND%"=="unit" goto :run_unit
if "%COMMAND%"=="integration" goto :run_integration
if "%COMMAND%"=="slow" goto :run_slow
if "%COMMAND%"=="architecture" goto :run_architecture
if "%COMMAND%"=="all" goto :run_all
if "%COMMAND%"=="help" goto :show_help
if "%COMMAND%"=="--help" goto :show_help
if "%COMMAND%"=="-h" goto :show_help

echo Unknown command: %COMMAND%
echo.
goto :show_help

:run_unit
echo Running Unit Tests (Fast)...
echo Excluding: e2e, integration, load, chaos tests
echo.
%PYTHON% -m pytest tests/ ^
    --ignore=tests/e2e ^
    --ignore=tests/integration ^
    --ignore=tests/load ^
    --ignore=tests/chaos ^
    -q --tb=short
echo.
echo [OK] Unit tests complete
goto :end

:run_integration
echo Running Integration Tests...
echo Requires: PostgreSQL, Redis (if available)
echo.
echo Warning: Some tests may fail if PostgreSQL is not running
echo.
%PYTHON% -m pytest -m integration -v --tb=short 2>nul
echo.
echo [OK] Integration tests complete (some may have failed)
goto :end

:run_slow
echo Running Slow Tests...
echo This may take 5-10 minutes
echo.
%PYTHON% -m pytest -m slow --run-slow -v --tb=short 2>nul
echo.
echo [OK] Slow tests complete
goto :end

:run_architecture
echo Running Architecture Tests...
echo Checking: Singleton patterns, fire-and-forget, global state
echo.
%PYTHON% -m pytest tests/architecture/ -v --tb=short 2>nul
echo.
echo [OK] Architecture audit complete
goto :end

:run_all
echo Running All Tests...
echo This includes unit, integration, and slow tests
echo.
call :run_unit
call :run_integration
call :run_slow
echo.
echo [OK] All test suites complete
goto :end

:show_help
echo Usage: .\scripts\run-tests.bat [COMMAND]
echo.
echo Commands:
echo   unit          Run fast unit tests (default, ~60s)
echo   integration   Run integration tests with real services (~5min)
echo   slow          Run slow/timing-dependent tests (~10min)
echo   architecture  Run architecture pattern tests
echo   all           Run all test suites
echo   help          Show this help message
echo.
echo Examples:
echo   .\scripts\run-tests.bat              # Run unit tests
echo   .\scripts\run-tests.bat unit         # Run unit tests
echo   .\scripts\run-tests.bat integration  # Run integration tests
echo   .\scripts\run-tests.bat all          # Run everything
echo.
echo Environment Variables:
echo   TEST_DB_URL      PostgreSQL connection string for integration tests
echo   USE_TESTCONTAINERS  Set to 'true' to use testcontainers (optional)
goto :end

:end
endlocal
