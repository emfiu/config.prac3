@echo off
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m src.translator %*
) else (
py -m src.translator %*
)
