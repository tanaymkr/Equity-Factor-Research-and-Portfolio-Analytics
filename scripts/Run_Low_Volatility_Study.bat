@echo off
cd /d "%~dp0.."
rem Low-volatility study on the point-in-time Nifty 100.
if not exist "outputs\prices\NIFTY100_HISTORY\prices.csv" (
 echo No historical Nifty 100 prices found. Run Run_Universe_History_Prices.bat first.
 pause
 exit /b 1
)
python scripts\run_factor_study.py --rules examples\low_volatility_study.json
if errorlevel 1 (
 echo Low-volatility study failed. Review the message above.
) else (
 start "" "outputs\research\low_volatility\report.html"
)
pause
