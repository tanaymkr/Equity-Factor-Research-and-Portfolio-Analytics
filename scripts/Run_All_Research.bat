@echo off
cd /d "%~dp0.."
rem Every research output from the saved historical prices. Nothing is downloaded.
if not exist "outputs\prices\NIFTY100_HISTORY\prices.csv" (
 echo No historical Nifty 100 prices found. Run Run_Universe_History_Prices.bat first.
 pause
 exit /b 1
)
python -m pip install --quiet -e .
python scripts\run_factor_study.py --rules examples\momentum_study.json || goto failed
python scripts\run_factor_study.py --rules examples\low_volatility_study.json || goto failed
python scripts\run_factor_index.py || goto failed
python scripts\run_portfolio_study.py || goto failed
start "" "outputs\research\momentum\report.html"
start "" "outputs\research\low_volatility\report.html"
start "" "outputs\indices\nifty100_momentum_20\report.html"
start "" "outputs\indices\nifty100_low_volatility_20\report.html"
start "" "outputs\research\portfolio\report.html"
pause
exit /b 0
:failed
echo A step failed. Review the message above.
pause
exit /b 1
