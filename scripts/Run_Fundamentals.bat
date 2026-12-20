@echo off
cd /d "%~dp0.."
rem Annual financial statements for every company that was in the Nifty 100
rem since March 2022, from Yahoo Finance. Earlier downloads are kept.
echo Checking packages...
python -m pip install --quiet -e .
if errorlevel 1 (
 echo Could not install the project packages. Review the message above.
 pause
 exit /b 1
)
if not exist "outputs\universe\NIFTY100\market_config_history.json" (
 echo No historical Nifty 100 list found. Run Run_Universe_History_Prices.bat first.
 pause
 exit /b 1
)
python scripts\run_fundamentals_pipeline.py --download
if errorlevel 1 (
 echo Download failed. Review the message above.
) else (
 start "" "outputs\fundamentals\NIFTY100_HISTORY\report.html"
)
pause
