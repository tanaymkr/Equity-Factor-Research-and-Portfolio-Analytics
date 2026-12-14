@echo off
cd /d "%~dp0.."
rem Momentum study on the corrected Nifty 100 prices. Nothing is downloaded.
if not exist "outputs\prices\NIFTY100\prices.csv" (
 echo No corrected Nifty 100 prices found. Run Run_Price_Corrections.bat first.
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
