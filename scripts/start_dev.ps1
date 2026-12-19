# Launch AP Guardian AI 2.0 (FastAPI Backend + Vite React Frontend)
Write-Host "Starting AP Guardian AI 2.0 Backend (http://127.0.0.1:8000)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\..'; python -m uvicorn backend.main:app --reload --port 8000"

Write-Host "Starting AP Guardian AI 2.0 Frontend (http://localhost:5173)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\..\frontend'; npm run dev"
