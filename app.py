import sys
import os
import tempfile

import numpy as np
from PIL import Image, ImageDraw

from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPainter, QColor, QPixmap, QBrush
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QGroupBox, QMessageBox,
    QStatusBar, QSpinBox,
)


class MaskCanvas(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 400)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background-color: #2b2b2b; border: 1px solid #555;")

        self.image_pil = None
        self.mask_pil = None
        self.drawing = False
        self.brush_size = 30
        self._scale = 1.0
        self._offset_x = 0.0
        self._offset_y = 0.0
        self._display_pm = None
        self._on_change = None

    def on_change(self, callback):
        """Called when mask changes (to update UI state)."""
        self._on_change = callback

    def load_image(self, path):
        self.image_pil = Image.open(path).convert("RGB")
        w, h = self.image_pil.size
        self.mask_pil = Image.new("L", (w, h), 0)
        self._rebuild_display()
        return True

    def update_from_pil(self, pil_image):
        self.image_pil = pil_image.copy()
        w, h = pil_image.size
        self.mask_pil = Image.new("L", (w, h), 0)
        self._rebuild_display()

    def _pil_to_pixmap(self, pil_img):
        tmp = os.path.join(tempfile.gettempdir(), "_er_tmp.png")
        pil_img.save(tmp, "PNG")
        return QPixmap(tmp)

    def _rebuild_display(self):
        if self.image_pil is None:
            return
        margin = 20
        vw = self.width() - 2 * margin
        vh = self.height() - 2 * margin
        if vw <= 0 or vh <= 0:
            return

        disp = self.image_pil.copy()
        disp.thumbnail((vw, vh), Image.LANCZOS)
        self._display_pm = self._pil_to_pixmap(disp)
        self._scale = disp.width / self.image_pil.width
        self._offset_x = (self.width() - disp.width) / 2
        self._offset_y = (self.height() - disp.height) / 2
        self._render()

    def _render(self):
        if self._display_pm is None:
            return
        canvas = QPixmap(self.size())
        canvas.fill(QColor(43, 43, 43))
        painter = QPainter(canvas)
        painter.drawPixmap(int(self._offset_x), int(self._offset_y), self._display_pm)

        # Draw mask as red overlay
        if self.mask_pil is not None and self.image_pil is not None:
            pil_arr = np.array(self.mask_pil)
            ys, xs = np.where(pil_arr > 128)
            if len(xs) > 0:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(QColor(255, 0, 0, 100)))
                step = max(1, len(xs) // 5000)
                for i in range(0, len(xs), step):
                    dx = xs[i] * self._scale + self._offset_x
                    dy = ys[i] * self._scale + self._offset_y
                    painter.drawEllipse(QPointF(dx, dy), 3, 3)
        painter.end()
        self.setPixmap(canvas)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rebuild_display()

    def _display_to_original(self, pos):
        x = (pos.x() - self._offset_x) / self._scale
        y = (pos.y() - self._offset_y) / self._scale
        return x, y

    def _paint_mask(self, pos, erase=False):
        if self.image_pil is None or self.mask_pil is None:
            return
        ox, oy = self._display_to_original(pos)
        r = self.brush_size / 2 / self._scale
        draw = ImageDraw.Draw(self.mask_pil)
        if erase:
            draw.ellipse([ox - r, oy - r, ox + r, oy + r], fill=0)
        else:
            draw.ellipse([ox - r, oy - r, ox + r, oy + r], fill=255)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.image_pil:
            self.drawing = True
            self._paint_mask(event.position(), event.modifiers() & Qt.ControlModifier)
            self._render()

    def mouseMoveEvent(self, event):
        if self.drawing and self.image_pil:
            self._paint_mask(event.position(), event.modifiers() & Qt.ControlModifier)
            self._render()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drawing = False
            self._render()
            if self._on_change:
                self._on_change()

    def get_mask_pil(self):
        return self.mask_pil

    def get_image_pil(self):
        return self.image_pil

    def clear_mask(self):
        if self.image_pil and self.mask_pil:
            w, h = self.image_pil.size
            self.mask_pil = Image.new("L", (w, h), 0)
            self._render()
            if self._on_change:
                self._on_change()

    def has_mask(self):
        if self.mask_pil is None:
            return False
        return np.array(self.mask_pil).any()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("图片消除工具")
        self.setMinimumSize(900, 650)
        self.resize(1100, 750)

        self.inpainter = None
        self.result_pil = None

        self._build_ui()
        self._connect_signals()
        self.canvas.on_change(self._update_button_states)
        self._update_button_states()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 10)

        cw = QWidget()
        cl = QVBoxLayout(cw)
        cl.setContentsMargins(0, 0, 0, 0)
        self.canvas = MaskCanvas()
        cl.addWidget(self.canvas)
        layout.addWidget(cw, stretch=3)

        right = QWidget()
        right.setFixedWidth(260)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(5, 0, 5, 0)

        fg = QGroupBox("文件")
        fl = QVBoxLayout(fg)
        self.btn_open = QPushButton("打开图片")
        self.btn_save = QPushButton("保存结果")
        self.btn_save.setEnabled(False)
        fl.addWidget(self.btn_open)
        fl.addWidget(self.btn_save)
        rl.addWidget(fg)

        bg = QGroupBox("画笔")
        bl = QVBoxLayout(bg)
        bl.addWidget(QLabel("画笔大小:"))
        self.spin_brush = QSpinBox()
        self.spin_brush.setRange(5, 200)
        self.spin_brush.setValue(30)
        self.spin_brush.setSuffix(" px")
        bl.addWidget(self.spin_brush)
        self.btn_clear = QPushButton("清除涂抹")
        self.btn_clear.setEnabled(False)
        bl.addWidget(self.btn_clear)
        hint = QLabel("按住 Ctrl+左键 擦除涂抹")
        hint.setStyleSheet("color: #888; font-size: 11px;")
        hint.setWordWrap(True)
        bl.addWidget(hint)
        rl.addWidget(bg)

        ag = QGroupBox("操作")
        al = QVBoxLayout(ag)
        self.btn_inpaint = QPushButton("消除")
        self.btn_inpaint.setEnabled(False)
        self.btn_inpaint.setStyleSheet(
            "QPushButton { background-color: #e74c3c; color: white; "
            "font-size: 15px; padding: 8px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #c0392b; }"
            "QPushButton:disabled { background-color: #95a5a6; }"
        )
        al.addWidget(self.btn_inpaint)
        rl.addWidget(ag)

        pg = QGroupBox("消除结果")
        pl = QVBoxLayout(pg)
        self.result_label = QLabel("暂无结果")
        self.result_label.setAlignment(Qt.AlignCenter)
        self.result_label.setMinimumHeight(200)
        self.result_label.setStyleSheet("background-color: #2b2b2b; color: #888;")
        pl.addWidget(self.result_label)
        rl.addWidget(pg)

        rl.addStretch()
        layout.addWidget(right)

        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("请打开一张图片")

    def _connect_signals(self):
        self.btn_open.clicked.connect(self._open_image)
        self.btn_save.clicked.connect(self._save_result)
        self.btn_inpaint.clicked.connect(self._run_inpaint)
        self.btn_clear.clicked.connect(self.canvas.clear_mask)
        self.spin_brush.valueChanged.connect(lambda v: setattr(self.canvas, 'brush_size', v))

    def _update_button_states(self):
        has_image = self.canvas.image_pil is not None
        has_mask = self.canvas.has_mask()
        has_result = self.result_pil is not None
        self.btn_inpaint.setEnabled(has_image and has_mask)
        self.btn_save.setEnabled(has_result)
        self.btn_clear.setEnabled(has_mask)
        self.status.showMessage(
            f"图片{'已加载' if has_image else '未加载'} | "
            f"涂抹{'已标记' if has_mask else '未标记'} | "
            f"结果{'已生成' if has_result else '暂无'}"
        )

    def _open_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "打开图片", "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.webp *.tiff)"
        )
        if not path:
            return
        try:
            self.canvas.load_image(path)
            self.result_pil = None
            self.result_label.clear()
            self.result_label.setText("暂无结果")
            self._update_button_states()
        except Exception as e:
            QMessageBox.critical(self, "错误", f"打开图片失败: {e}")

    def _ensure_inpainter(self):
        if self.inpainter is None:
            self.status.showMessage("正在加载 LaMa 模型，请稍候...")
            QApplication.processEvents()
            from inpainter import LaMaInpainter
            self.inpainter = LaMaInpainter()
            self.status.showMessage("模型已加载")

    def _run_inpaint(self):
        image_pil = self.canvas.get_image_pil()
        mask_pil = self.canvas.get_mask_pil()

        if image_pil is None or mask_pil is None:
            QMessageBox.warning(self, "提示", "请先打开图片并涂抹要消除的区域")
            return

        white_px = np.array(mask_pil).sum() // 255
        if white_px == 0:
            QMessageBox.warning(self, "提示", "请涂抹要消除的区域")
            return

        try:
            self._ensure_inpainter()
        except Exception as e:
            QMessageBox.critical(self, "错误", f"模型加载失败: {e}")
            return

        self.btn_inpaint.setEnabled(False)
        self.status.showMessage("正在消除，请稍候...")
        QApplication.processEvents()

        try:
            self.result_pil = self.inpainter.inpaint(image_pil, mask_pil)
        except Exception as e:
            self.btn_inpaint.setEnabled(True)
            QMessageBox.critical(self, "错误", f"消除失败:\n{e}")
            return

        self.canvas.update_from_pil(self.result_pil)

        tmp = os.path.join(tempfile.gettempdir(), "_er_preview.png")
        preview = self.result_pil.copy()
        preview.thumbnail((self.result_label.width(), self.result_label.height()), Image.LANCZOS)
        preview.save(tmp, "PNG")
        self.result_label.setPixmap(QPixmap(tmp))

        self.status.showMessage("消除完成！可以继续涂抹消除其他区域，或保存结果")
        self._update_button_states()

    def _save_result(self):
        if self.result_pil is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "保存结果", "result.png",
            "PNG (*.png);;JPEG (*.jpg *.jpeg);;BMP (*.bmp)"
        )
        if path:
            self.result_pil.save(path)
            self.status.showMessage(f"已保存: {os.path.basename(path)}")


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    palette = app.palette()
    palette.setColor(palette.ColorRole.Window, QColor(53, 53, 53))
    palette.setColor(palette.ColorRole.WindowText, QColor(220, 220, 220))
    palette.setColor(palette.ColorRole.Base, QColor(42, 42, 42))
    palette.setColor(palette.ColorRole.AlternateBase, QColor(66, 66, 66))
    palette.setColor(palette.ColorRole.Text, QColor(220, 220, 220))
    palette.setColor(palette.ColorRole.Button, QColor(53, 53, 53))
    palette.setColor(palette.ColorRole.ButtonText, QColor(220, 220, 220))
    palette.setColor(palette.ColorRole.Highlight, QColor(231, 76, 60))
    palette.setColor(palette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()