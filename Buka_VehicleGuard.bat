@echo off
title VehicleGuard AI - ALPR & Lost Vehicle Verification
color 0C
chcp 65001 >nul

echo ===============================================================================
echo                🚔 SELAMAT DATANG DI VEHICLEGUARD AI 🚔
echo     Sistem Verifikasi Kendaraan Hilang dengan Computer Vision & ALPR
echo ===============================================================================
echo.

cd /d "%~dp0"
if exist "vehicleguard\" (
    cd vehicleguard
)

echo [1/3] Memeriksa & menjalankan backend FastAPI di port 8000...
start "VehicleGuard Backend" /d "backend" python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

echo [2/3] Memulai frontend Vite di port 5173...
start "" "http://localhost:5173"

echo [3/3] Menjalankan server development frontend...
cd frontend
call npm run dev

pause
