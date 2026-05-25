#!/bin/bash
# 打包脚本 - macOS
# 使用方法: bash build_mac.sh

set -e

echo "=== 图片消除工具 macOS 打包 ==="

# 检查 PyInstaller
if ! command -v pyinstaller &>/dev/null; then
    echo "安装 PyInstaller..."
    pip install pyinstaller
fi

# 清理旧构建
rm -rf build dist

# 打包
pyinstaller --name "图片消除工具" \
    --windowed \
    --onedir \
    --noconfirm \
    --add-data "inpainter.py:." \
    --hidden-import simple_lama_inpainting \
    --hidden-import PIL \
    --hidden-import numpy \
    --hidden-import torch \
    --hidden-import torchvision \
    app.py

echo ""
echo "=== 打包完成 ==="
echo "应用位于: dist/图片消除工具/"
echo "双击 dist/图片消除工具.app 即可运行"
