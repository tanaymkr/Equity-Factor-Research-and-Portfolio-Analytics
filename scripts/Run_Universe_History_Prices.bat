@echo off
cd /d "%~dp0.."
rem Prices for every company that was in the Nifty 100 since March 2022,
rem including those that have since left, for point-in-time research.
python scripts\run_universe.py
if errorlevel 1 (
 echo Could not build the price config. Run Run_Universe.bat first.
 pause
 exit /b 1
)
python scripts\run_universe_history.py
if errorlevel 1 (
 echo Could not rebuild the historical lists. Review the message above.
 pause
 exit /b 1
)
python scripts\run_price_pipeline.py --download --skip-unavailable --config outputs\universe\NIFTY100\market_config_history.json --output outputs\prices\NIFTY100_HISTORY
if errorlevel 1 (
 echo Price download failed. Review the message above.
) else (
 start "" "outputs\prices\NIFTY100_HISTORY\report.html"
)
pause
