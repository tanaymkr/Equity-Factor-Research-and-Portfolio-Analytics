@echo off
cd /d "%~dp0.."
rem Momentum study on the point-in-time Nifty 100. Nothing is downloaded.
if not exist "outputs\prices\NIFTY100_HISTORY\prices.csv" (
 echo No historical Nifty 100 prices found. Run Run_Universe_History_Prices.bat first.
 pause
 exit /b 1
)
python scripts\run_momentum_study.py
if errorlevel 1 (
 echo Momentum study failed. Review the message above.
) else (
 start "" "outputs\research\momentum\report.html"
)
pause
