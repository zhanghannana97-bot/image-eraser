@echo off
REM 打包脚本 - Windows
REM 使用方法: build_win.bat

echo === 图片消除工具 Windows 打包 ===

where pyinstaller >nul 2>nul
if %errorlevel% neq 0 (
    echo 安装 PyInstaller...
    pip install pyinstaller
)

if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

pyinstaller --name "ImageEraser" ^
    --windowed ^
    --onedir ^
    --noconfirm ^
    --add-data "inpainter.py;." ^
    --hidden-import simple_lama_inpainting ^
    --hidden-import PIL ^
    --hidden-import numpy ^
    --hidden-import torch ^
    --hidden-import torchvision ^
    app.py

echo.
echo === 打包完成 ===
echo 应用位于: dist\ImageEraser\
echo 运行 dist\ImageEraser\ImageEraser.exe 即可
pause
