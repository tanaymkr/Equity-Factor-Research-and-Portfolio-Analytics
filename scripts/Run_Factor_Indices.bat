@echo off
cd /d "%~dp0.."
rem Momentum and low-volatility indices on the point-in-time Nifty 100.
if not exist "outputs\prices\NIFTY100_HISTORY\prices.csv" (
 echo No historical Nifty 100 prices found. Run Run_Universe_History_Prices.bat first.
 pause
 exit /b 1
)
python scripts\run_factor_index.py
if errorlevel 1 (
 echo Index calculation failed. Review the message above.
) else (
 start "" "outputs\indices\nifty100_momentum_20\report.html"
 start "" "outputs\indices\nifty100_low_volatility_20\report.html"
)
pause
