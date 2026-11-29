@echo off
setlocal DisableDelayedExpansion

rem Direct invocation lets a bili.cmd shim return without CALL re-expanding arguments.
if defined BILI_UPSTREAM_PROXY goto upstream
bili --no-auto-update codex -- -c features.context_management=false %*
exit /b %ERRORLEVEL%

:upstream
bili -F "%BILI_UPSTREAM_PROXY%" --no-auto-update codex -- -c features.context_management=false %*
exit /b %ERRORLEVEL%
