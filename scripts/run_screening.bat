@echo off
REM スクリーニングは全銘柄の株価・財務情報を取得するため重い。
REM タスクスケジューラで週1回(例: 月曜朝)のトリガーを設定して実行する想定。

cd /d "%~dp0.."

".venv\Scripts\python.exe" scripts\run_screening.py
