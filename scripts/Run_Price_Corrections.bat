@echo off
cd /d "%~dp0.."
rem Apply the price corrections to the Nifty 100 prices already downloaded.
rem Nothing is downloaded. Installs pandas and NumPy the first time.
echo Checking packages...
python -m pip install --quiet -e .
if errorlevel 1 (
 echo Could not install the project packages. Review the message above.
 pause
 exit /b 1
)
if not exist "outputs\universe\NIFTY100\market_config.json" (
 echo No saved Nifty 100 prices found. Run Run_Universe_Prices.bat instead.
 pause
 exit /b 1
)
python scripts\run_price_pipeline.py --config outputs\universe\NIFTY100\market_config.json --output outputs\prices\NIFTY100
if errorlevel 1 (
 echo Price corrections failed. Review the message above.
) else (
 start "" "outputs\prices\NIFTY100\report.html"
)
pause
