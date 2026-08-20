@echo off
REM 平日朝にWindowsタスクスケジューラから実行する想定のバッチファイル。
REM タスクスケジューラの登録例・曜日を絞った運用方法は README.md を参照。
REM (曜日の絞り込みはこのファイルではなく、タスクスケジューラのトリガー設定で行う)

cd /d "%~dp0.."

".venv\Scripts\python.exe" scripts\run_earnings_calendar.py
