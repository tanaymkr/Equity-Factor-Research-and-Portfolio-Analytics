@echo off
cd /d "%~dp0.."
rem Value, quality, size, growth, dividend-yield and multi-factor studies, the
rem factor comparison and the multi-factor portfolio. Nothing is downloaded.
if not exist "outputs\fundamentals\NIFTY100_HISTORY\fundamentals.csv" (
 echo No financial statements found. Run Run_Fundamentals.bat first.
 pause
 exit /b 1
)
if not exist "outputs\prices\NIFTY100_HISTORY\prices.csv" (
 echo No historical Nifty 100 prices found. Run Run_Universe_History_Prices.bat first.
 pause
 exit /b 1
)
echo Checking packages...
python -m pip install --quiet -e .
for %%s in (value quality size growth dividend_yield multi_factor) do (
 python scripts\run_factor_study.py --rules examples\%%s_study.json || goto failed
)
python scripts\run_factor_comparison.py || goto failed
python scripts\run_portfolio_study.py --rules examples\portfolio_multi_factor.json --output outputs\research\portfolio_multi_factor || goto failed
start "" "outputs\research\factor_comparison\report.html"
start "" "outputs\research\multi_factor\report.html"
start "" "outputs\research\portfolio_multi_factor\report.html"
pause
exit /b 0
:failed
echo A step failed. Review the message above.
pause
exit /b 1
