@echo off
REM ============================================================
REM build_exe.bat
REM Windows uzerinde tek dosyalik .exe uretir (Link Budget Calculator).
REM Bu betigi Windows'ta calistirmalisiniz (PyInstaller capraz derleme
REM yapmaz; .exe uretmek icin gercek bir Windows makinesi/VM gerekir).
REM
REM Kullanim:
REM   1) Python 3.9+ kurulu olsun (https://python.org, "Add to PATH" isaretli)
REM   2) Bu klasorde: build_exe.bat dosyasina cift tiklayin
REM      veya komut satirindan: build_exe.bat
REM ============================================================

echo [1/3] Bagimliliklar kuruluyor (pyinstaller)...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo [2/3] Onceki build klasorleri temizleniyor...
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul
del /q LinkBudgetCalculator.spec 2>nul

echo [3/3] .exe olusturuluyor...
python -m PyInstaller --onefile --windowed --name "LinkBudgetCalculator" ^
    --add-data "rf_engine.py;." ^
    link_budget_calculator.py

echo.
echo ============================================================
echo  Tamamlandi. Exe dosyasi: dist\LinkBudgetCalculator.exe
echo ============================================================
pause
