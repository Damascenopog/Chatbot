@echo off
chcp 65001 >nul
title Compilador do Chatbot IMPORPLAY
echo ===================================================
echo   Compilador do Chatbot IMPORPLAY (.EXE Windows)
echo ===================================================
echo.

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ [ERRO] Python não foi encontrado no PATH do sistema.
    echo Instale o Python (marque a opcao 'Add Python to PATH') e tente novamente.
    pause
    exit /b 1
)

echo 📦 [1/3] Verificando e instalando PyInstaller e pacotes...
python -m pip install --upgrade pyinstaller requests qrcode pillow

echo.
echo ⚙️  [2/3] Compilando iniciar.py em arquivo unico (.exe)...
pyinstaller --noconfirm --clean --onefile --console --hidden-import dashboard --name "Chatbot-Imporplay" iniciar.py

echo.
echo ===================================================
if exist "dist\Chatbot-Imporplay.exe" (
    echo ✅ [SUCESSO] Executavel gerado em: dist\Chatbot-Imporplay.exe
    copy /y "dist\Chatbot-Imporplay.exe" "Chatbot-Imporplay.exe" >nul
    echo ✅ Copiado para a pasta raiz: Chatbot-Imporplay.exe
) else (
    echo ❌ [FALHA] Nao foi possivel localizar o executavel gerado.
)
echo ===================================================
echo.
pause
