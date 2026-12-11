@echo off
rem Nightly forward test of the noise-area strategy (stage 1). Schedule it after the 16:00 New York close.
rem Pays without asking, but never more than --max-cost per download; output appends to data\forward\log.txt.
cd /d "%~dp0.."
if not exist "..\data\forward" mkdir "..\data\forward"
echo ==== %date% %time% >> "..\data\forward\log.txt"
python -m app.cli forward-test --yes --max-cost 0.25 >> "..\data\forward\log.txt" 2>&1
