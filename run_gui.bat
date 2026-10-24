@echo off
rem NHL 24 Roster Editor - starts the local editor and opens it in your browser.
cd /d "%~dp0"
python -c "import lz4, xxhash" 2>nul || python -m pip install lz4 xxhash
python tool\gui\server.py
pause
