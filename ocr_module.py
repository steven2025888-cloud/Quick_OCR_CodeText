"""
OCR识别模块
支持两种识别引擎：EasyOCR（本地）和 阿里云OCR（云端）
"""
import os
import sys
import time
import warnings
import tempfile
import base64
import json
from io import BytesIO
from PIL import Image
from PyQt5.QtWidgets import QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit, QApplication
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QPixmap, QPainter, QColor
import pyperclip

# 屏蔽 PyTorch pin_memory 警告
warnings.filterwarnings("ignore", message=".*pin_memory.*")


def log(msg):
    """写入日志"""
    try:
        with open("app.log", "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except:
        pass


# ==================== EasyOCR 引擎 ====================
_ocr_reader = None


def get_ocr_reader():
    """获取EasyOCR读取器（延迟加载，只初始化一次）"""
    global _ocr_reader
    if _ocr_reader is None:
        try:
            log("正在初始化EasyOCR读取器...")
            import easyocr
            _ocr_reader = easyocr.Reader(['ch_sim', 'en'], gpu=False)
            log("EasyOCR读取器初始化完成")
        except Exception as e:
            log(f"EasyOCR初始化失败: {e}")
            return None
    return _ocr_reader


def ocr_easyocr(image_path):
    """使用EasyOCR识别图片文字"""
    reader = get_ocr_reader()
    if reader is None:
        raise RuntimeError("EasyOCR初始化失败，请检查是否正确安装")

    results = reader.readtext(image_path, detail=1)
    text_list = []
    for result in results:
        if isinstance(result, (list, tuple)) and len(result) >= 2:
            t = result[1]
            if t:
                text_list.append(str(t).strip())
    return '\n'.join(text_list)


# ==================== 阿里云OCR 引擎 ====================

def ocr_aliyun(image_path, access_key_id, access_key_secret):
    """使用阿里云OCR统一识别接口 RecognizeAllText"""
    from alibabacloud_ocr_api20210707.client import Client
    from alibabacloud_ocr_api20210707 import models as ocr_models
    from alibabacloud_tea_openapi import models as open_api_models
    from alibabacloud_tea_util import models as util_models

    config = open_api_models.Config(
        access_key_id=access_key_id,
        access_key_secret=access_key_secret
    )
    config.endpoint = 'ocr-api.cn-hangzhou.aliyuncs.com'
    client = Client(config)

    # 读取图片并传入流
    with open(image_path, 'rb') as f:
        body_stream = BytesIO(f.read())

    # 使用 RecognizeAllText（OCR统一识别），Type="General" 为通用文字识别
    recognize_request = ocr_models.RecognizeAllTextRequest(
        body=body_stream,
        type='General'
    )

    runtime = util_models.RuntimeOptions()
    response = client.recognize_all_text_with_options(recognize_request, runtime)

    # 返回结构: response.body.data 包含 content 字段（所有文字汇总）
    data = response.body.data
    if data and hasattr(data, 'content') and data.content:
        return data.content.strip()

    # 兜底：尝试从 sub_images 中提取文字
    if data and hasattr(data, 'sub_images') and data.sub_images:
        texts = []
        for sub in data.sub_images:
            if hasattr(sub, 'block_info') and sub.block_info:
                block_info = sub.block_info
                if hasattr(block_info, 'block_details') and block_info.block_details:
                    for block in block_info.block_details:
                        if hasattr(block, 'block_content') and block.block_content:
                            texts.append(block.block_content)
        if texts:
            return '\n'.join(texts).strip()

    return ''


# ==================== UI 组件 ====================


class OcrEditDialog(QDialog):
    """OCR结果可编辑弹窗"""
    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("OCR识别结果")
        self.resize(600, 300)
        self.setModal(True)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        tip = QLabel("识别到的文字（可修改）:")
        tip_font = QFont()
        tip_font.setPointSize(11)
        tip.setFont(tip_font)
        layout.addWidget(tip)

        self.editor = QTextEdit(self)
        self.editor.setPlainText(text or "")
        self.editor.setFont(QFont("Consolas", 11))
        self.editor.setMinimumHeight(150)
        layout.addWidget(self.editor)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        copy_btn = QPushButton("复制")
        copy_btn.setFont(self._bold_font(11))
        copy_btn.setMinimumHeight(40)
        copy_btn.setMinimumWidth(100)
        copy_btn.setStyleSheet("background-color: #4CAF50; color: white; border-radius: 3px;")
        copy_btn.clicked.connect(self.copy_and_close)
        btn_layout.addWidget(copy_btn)

        btn_layout.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setFont(self._bold_font(11))
        cancel_btn.setMinimumHeight(40)
        cancel_btn.setMinimumWidth(100)
        cancel_btn.setStyleSheet("background-color: #f44336; color: white; border-radius: 3px;")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

    def _bold_font(self, size):
        f = QFont()
        f.setPointSize(size)
        f.setBold(True)
        return f

    def copy_and_close(self):
        text = self.editor.toPlainText().strip()
        if text:
            pyperclip.copy(text)
            log(f"已复制到剪贴板: {text[:50]}...")
        self.accept()

    def get_text(self):
        return self.editor.toPlainText().strip()


class ScreenshotWidget(QWidget):
    """截图选择窗口"""
    screenshot_taken = pyqtSignal(object)

    def __init__(self, screenshot_pixmap):
        super().__init__()
        self.screenshot_pixmap = screenshot_pixmap
        self.start_pos = None
        self.end_pos = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setWindowState(Qt.WindowFullScreen)
        self.setCursor(Qt.CrossCursor)

    def paintEvent(self, event):
        from PyQt5.QtGui import QPainter, QPen
        from PyQt5.QtCore import QRect

        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.screenshot_pixmap)

        if self.start_pos and self.end_pos:
            x = min(self.start_pos.x(), self.end_pos.x())
            y = min(self.start_pos.y(), self.end_pos.y())
            w = abs(self.end_pos.x() - self.start_pos.x())
            h = abs(self.end_pos.y() - self.start_pos.y())

            painter.fillRect(self.rect(), QColor(0, 0, 0, 100))
            painter.drawPixmap(x, y, self.screenshot_pixmap, x, y, w, h)

            pen = QPen(QColor(0, 180, 255), 2)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(x, y, w, h)

    def mousePressEvent(self, event):
        self.start_pos = event.pos()
        self.end_pos = event.pos()
        self.update()

    def mouseMoveEvent(self, event):
        self.end_pos = event.pos()
        self.update()

    def mouseReleaseEvent(self, event):
        self.end_pos = event.pos()
        self.hide()

        x1 = min(self.start_pos.x(), self.end_pos.x())
        y1 = min(self.start_pos.y(), self.end_pos.y())
        x2 = max(self.start_pos.x(), self.end_pos.x())
        y2 = max(self.start_pos.y(), self.end_pos.y())

        if x2 - x1 < 10 or y2 - y1 < 10:
            log("选择区域太小，取消")
            self.close()
            return

        log(f"截图区域: ({x1}, {y1}) -> ({x2}, {y2})")

        try:
            cropped_pixmap = self.screenshot_pixmap.copy(x1, y1, x2 - x1, y2 - y1)
            log(f"裁剪完成: {cropped_pixmap.width()}x{cropped_pixmap.height()}")

            from PyQt5.QtCore import QBuffer, QIODevice
            buffer = QBuffer()
            buffer.open(QIODevice.ReadWrite)
            cropped_pixmap.save(buffer, "PNG")

            img = Image.open(BytesIO(buffer.data()))
            img = img.convert('RGB')

            log(f"转换为PIL Image完成: {img.size}")
            self.screenshot_taken.emit(img)
        except Exception as e:
            log(f"裁剪图像失败: {e}")
            import traceback
            traceback.print_exc()

        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class OCRThread(QThread):
    """OCR识别线程，支持 easyocr / aliyun 两种引擎"""
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, image_path, engine="easyocr", aliyun_key_id="", aliyun_key_secret=""):
        super().__init__()
        self.image_path = image_path
        self.engine = engine
        self.aliyun_key_id = aliyun_key_id
        self.aliyun_key_secret = aliyun_key_secret

    def run(self):
        log(f"OCR线程启动，引擎: {self.engine}")
        try:
            if not os.path.exists(self.image_path):
                self.error.emit("图像文件不存在")
                return

            log("开始OCR识别...")

            if self.engine == "aliyun":
                text = ocr_aliyun(self.image_path, self.aliyun_key_id, self.aliyun_key_secret)
            else:
                text = ocr_easyocr(self.image_path)

            log(f"OCR识别完成，文字长度: {len(text)}")

            if text:
                log(f"OCR结果: {text[:100]}")
                self.finished.emit(text)
            else:
                self.error.emit("未识别到文字（可尝试：扩大截图区域/提高对比度）")

        except Exception as e:
            log(f"OCR识别失败: {e}")
            import traceback
            log(traceback.format_exc())
            self.error.emit(f"OCR识别失败: {str(e)}")
        finally:
            log("OCR线程执行完毕")
