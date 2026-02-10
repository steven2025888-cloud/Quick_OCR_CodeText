import sys
import json
import os
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton,
                             QLineEdit, QLabel, QMessageBox, QFileDialog, QTextEdit, QDialog, QSpinBox, QSystemTrayIcon,
                             QMenu, QShortcut)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QEvent
from PyQt5.QtGui import QFont, QIcon, QColor, QKeySequence
from pynput import keyboard
from pynput.keyboard import Controller, Key
import time
import threading
import ctypes
import ctypes.wintypes
import winreg
import pyperclip
from PIL import Image
import base64
import urllib.request
import urllib.parse
from io import BytesIO

import tempfile
import subprocess

# 导入OCR模块
try:
    from ocr_module import OCRThread, ScreenshotWidget, OcrEditDialog
except ImportError:
    # 如果导入失败，使用本地定义（备用）
    pass

# 全局配置
TAB_SPACES = 4  # Tab转换为的空格数
APP_PATH = None  # 程序路径（exe或py文件）

# 日志文件
LOG_FILE = "app.log"


def log(msg):
    """写入日志"""
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except:
        pass


class GlobalKeyListener(QThread):
    """全局快捷键监听线程"""

    def __init__(self, replacements, tab_spaces=4):
        super().__init__()
        self.replacements = replacements  # 直接引用，不复制
        self.tab_spaces = tab_spaces
        self.running = True
        self.buffer = ""
        self.last_key_time = time.time()
        self.buffer_timeout = 3.0
        self.keyboard_controller = Controller()
        self.is_replacing = False
        self.last_replacement_time = 0
        self.listener = None
        self.current_window = None  # 当前窗口句柄
        self.update_current_window()

    def update_current_window(self):
        """更新当前活动窗口"""
        try:
            self.current_window = ctypes.windll.user32.GetForegroundWindow()
        except:
            self.current_window = None

    def check_window_changed(self):
        """检查窗口是否切换"""
        try:
            new_window = ctypes.windll.user32.GetForegroundWindow()
            if new_window != self.current_window:
                self.current_window = new_window
                # 窗口切换时清空缓冲区，避免累积错误字符
                self.buffer = ""
                return True
            return False
        except:
            return False

    def update_replacements(self, replacements):
        """更新替换词典"""
        self.replacements = replacements
        log(f"监听器已更新，当前触发词: {list(self.replacements.keys())}")

    def run(self):
        def on_press(key):
            # 如果正在替换，忽略所有按键
            if self.is_replacing:
                return

            try:
                current_time = time.time()

                # 检查窗口是否切换 - 但不清空缓冲区
                if self.check_window_changed():
                    log(f"窗口已切换到: {self.current_window}")

                # 处理退格键 - 从缓冲区删除最后一个字符
                if key == keyboard.Key.backspace:
                    if len(self.buffer) > 0:
                        self.buffer = self.buffer[:-1]
                        log(f"退格，缓冲区: '{self.buffer}'")
                    self.last_key_time = current_time
                    return

                # 处理回车键 - 清空缓冲区
                if key == keyboard.Key.enter:
                    log("回车，清空缓冲区")
                    self.buffer = ""
                    self.last_key_time = current_time
                    return

                # 处理Tab键 - 不清空缓冲区，只更新时间
                if key == keyboard.Key.tab:
                    self.last_key_time = current_time
                    return

                # 超时清空缓冲区
                if current_time - self.last_key_time > self.buffer_timeout:
                    self.buffer = ""

                self.last_key_time = current_time

                # 获取按键字符
                char = None
                if hasattr(key, 'char') and key.char:
                    char = key.char

                if char:
                    # 添加字符到缓冲区
                    self.buffer += char

                    # 限制缓冲区大小
                    if len(self.buffer) > 200:
                        self.buffer = self.buffer[-200:]

                    log(f"缓冲区: '{self.buffer}'")

                    # 检查缓冲区是否完全匹配任何触发词
                    for trigger_word in sorted(self.replacements.keys(), key=len, reverse=True):
                        if self.buffer == trigger_word:
                            log(f"[MATCH] 完全匹配触发词: '{trigger_word}'")
                            replacement_text = self.replacements[trigger_word]
                            self.is_replacing = True
                            self.buffer = ""  # 立即清空缓冲区
                            threading.Thread(target=self.do_replacement_immediate,
                                             args=(trigger_word, replacement_text)).start()
                            break

            except Exception as e:
                log(f"按键处理错误: {e}")
                self.is_replacing = False

        try:
            self.listener = keyboard.Listener(on_press=on_press)
            self.listener.start()
            self.listener.join()
        except Exception as e:
            log(f"监听器错误: {e}")

    def do_replacement_immediate(self, trigger_word, replacement_text):
        """立即替换操作（使用剪贴板粘贴）"""
        try:
            # 保存原剪贴板内容
            try:
                original_clipboard = pyperclip.paste()
            except:
                original_clipboard = ""

            # 删除触发词
            for _ in range(len(trigger_word)):
                self.keyboard_controller.press(keyboard.Key.backspace)
                self.keyboard_controller.release(keyboard.Key.backspace)
                time.sleep(0.01)

            time.sleep(0.05)

            # 将替换内容复制到剪贴板
            pyperclip.copy(replacement_text)
            time.sleep(0.05)

            # 粘贴 (Ctrl+V)
            self.keyboard_controller.press(keyboard.Key.ctrl)
            self.keyboard_controller.press('v')
            self.keyboard_controller.release('v')
            self.keyboard_controller.release(keyboard.Key.ctrl)
            time.sleep(0.1)

            # 恢复原剪贴板内容
            pyperclip.copy(original_clipboard)

            # 替换完成，允许新的替换
            self.is_replacing = False

        except Exception as e:
            log(f"替换失败: {e}")
            self.is_replacing = False

    def do_replacement(self, trigger_word, replacement_text, trigger_char):
        """执行替换操作"""
        try:
            log(f"开始替换: '{trigger_word}' -> '{replacement_text}' (触发字符: '{trigger_char}')")

            # 删除触发词
            for _ in range(len(trigger_word)):
                self.keyboard_controller.press(keyboard.Key.backspace)
                self.keyboard_controller.release(keyboard.Key.backspace)
                time.sleep(0.02)

            # 删除触发字符
            self.keyboard_controller.press(keyboard.Key.backspace)
            self.keyboard_controller.release(keyboard.Key.backspace)
            time.sleep(0.02)

            time.sleep(0.08)

            # 输入替换文本 - 将|替换为Enter（真正的换行）
            lines = replacement_text.split('|')
            for i, line in enumerate(lines):
                # 逐字符输入
                for char in line:
                    try:
                        if char == '\t':
                            # 用指定数量的空格代替Tab
                            for _ in range(self.tab_spaces):
                                self.keyboard_controller.type(' ')
                                time.sleep(0.005)
                        else:
                            self.keyboard_controller.type(char)
                            time.sleep(0.01)
                    except Exception as e:
                        log(f"输入字符失败 '{char}': {e}")

                # 换行 - 用Enter
                if i < len(lines) - 1:
                    self.keyboard_controller.press(keyboard.Key.enter)
                    self.keyboard_controller.release(keyboard.Key.enter)
                    time.sleep(0.02)

            # 在最后添加触发字符
            self.keyboard_controller.type(trigger_char)
            time.sleep(0.01)

            log(f"替换完成")
            self.buffer = ""
            self.last_replacement_time = time.time()
            time.sleep(0.3)
            self.is_replacing = False

        except Exception as e:
            log(f"替换失败: {e}")
            self.is_replacing = False

    def stop(self):
        self.running = False
        try:
            if self.listener:
                self.listener.stop()
        except:
            pass


class SettingsDialog(QDialog):
    """设置对话框"""

    def __init__(self, tab_spaces, ocr_shortcut="Ctrl+Shift+A",
                 ocr_engine="easyocr", aliyun_key_id="", aliyun_key_secret="",
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setGeometry(300, 300, 500, 650)
        self.tab_spaces = tab_spaces
        self.ocr_shortcut = ocr_shortcut
        self.ocr_engine = ocr_engine
        self.aliyun_key_id = aliyun_key_id
        self.aliyun_key_secret = aliyun_key_secret
        self.autostart_enabled = self.is_autostart_enabled()
        self.init_ui()

    def is_autostart_enabled(self):
        """检查开机自启是否启用"""
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Run")
            winreg.QueryValueEx(key, "TextReplacer")
            winreg.CloseKey(key)
            return True
        except:
            return False

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # Tab空格数设置
        label = QLabel("Tab键转换为空格数:")
        label_font = QFont()
        label_font.setPointSize(12)
        label.setFont(label_font)
        layout.addWidget(label)

        self.spin_box = QSpinBox()
        self.spin_box.setMinimum(1)
        self.spin_box.setMaximum(8)
        self.spin_box.setValue(self.tab_spaces)
        spin_font = QFont()
        spin_font.setPointSize(13)
        self.spin_box.setFont(spin_font)
        self.spin_box.setMinimumHeight(40)
        layout.addWidget(self.spin_box)

        info = QLabel("提示: 代码中的Tab会被转换为对应数量的空格")
        info_font = QFont()
        info_font.setPointSize(10)
        info.setFont(info_font)
        info.setStyleSheet("color: #666;")
        layout.addWidget(info)

        layout.addSpacing(10)

        # 开机自启设置
        autostart_label = QLabel("开机自启:")
        autostart_label_font = QFont()
        autostart_label_font.setPointSize(12)
        autostart_label.setFont(autostart_label_font)
        layout.addWidget(autostart_label)

        self.autostart_btn = QPushButton("启用" if not self.autostart_enabled else "禁用")
        autostart_btn_font = QFont()
        autostart_btn_font.setPointSize(12)
        autostart_btn_font.setBold(True)
        self.autostart_btn.setFont(autostart_btn_font)
        self.autostart_btn.setMinimumHeight(40)
        if self.autostart_enabled:
            self.autostart_btn.setStyleSheet("background-color: #4CAF50; color: white; border-radius: 3px;")
        else:
            self.autostart_btn.setStyleSheet("background-color: #f44336; color: white; border-radius: 3px;")
        self.autostart_btn.clicked.connect(self.toggle_autostart_setting)
        layout.addWidget(self.autostart_btn)

        layout.addSpacing(10)

        # OCR快捷键设置
        ocr_label = QLabel("OCR截图快捷键:")
        ocr_label_font = QFont()
        ocr_label_font.setPointSize(12)
        ocr_label.setFont(ocr_label_font)
        layout.addWidget(ocr_label)

        self.ocr_shortcut_input = QLineEdit()
        self.ocr_shortcut_input.setText(self.ocr_shortcut)
        self.ocr_shortcut_input.setPlaceholderText("例如: Ctrl+Shift+A")
        ocr_shortcut_font = QFont()
        ocr_shortcut_font.setPointSize(12)
        self.ocr_shortcut_input.setFont(ocr_shortcut_font)
        self.ocr_shortcut_input.setMinimumHeight(40)
        layout.addWidget(self.ocr_shortcut_input)

        ocr_info = QLabel("提示: 快捷键格式如 Ctrl+Shift+A, Alt+O 等")
        ocr_info_font = QFont()
        ocr_info_font.setPointSize(10)
        ocr_info.setFont(ocr_info_font)
        ocr_info.setStyleSheet("color: #666;")
        layout.addWidget(ocr_info)

        layout.addSpacing(10)

        # OCR识别引擎选择
        from PyQt5.QtWidgets import QComboBox, QGroupBox
        engine_label = QLabel("OCR识别引擎:")
        engine_label_font = QFont()
        engine_label_font.setPointSize(12)
        engine_label.setFont(engine_label_font)
        layout.addWidget(engine_label)

        self.engine_combo = QComboBox()
        engine_combo_font = QFont()
        engine_combo_font.setPointSize(12)
        self.engine_combo.setFont(engine_combo_font)
        self.engine_combo.setMinimumHeight(40)
        self.engine_combo.addItem("EasyOCR（本地识别）", "easyocr")
        self.engine_combo.addItem("阿里云OCR（云端识别）", "aliyun")
        # 设置当前选中
        idx = self.engine_combo.findData(self.ocr_engine)
        if idx >= 0:
            self.engine_combo.setCurrentIndex(idx)
        self.engine_combo.currentIndexChanged.connect(self.on_engine_changed)
        layout.addWidget(self.engine_combo)

        # 阿里云配置区域
        self.aliyun_group = QGroupBox("阿里云OCR配置")
        aliyun_group_font = QFont()
        aliyun_group_font.setPointSize(11)
        self.aliyun_group.setFont(aliyun_group_font)
        aliyun_layout = QVBoxLayout()
        aliyun_layout.setSpacing(8)

        ak_label = QLabel("AccessKey ID:")
        ak_label.setFont(aliyun_group_font)
        aliyun_layout.addWidget(ak_label)

        self.ak_id_input = QLineEdit()
        self.ak_id_input.setText(self.aliyun_key_id)
        self.ak_id_input.setPlaceholderText("输入阿里云 AccessKey ID")
        self.ak_id_input.setFont(engine_combo_font)
        self.ak_id_input.setMinimumHeight(35)
        aliyun_layout.addWidget(self.ak_id_input)

        sk_label = QLabel("AccessKey Secret:")
        sk_label.setFont(aliyun_group_font)
        aliyun_layout.addWidget(sk_label)

        self.ak_secret_input = QLineEdit()
        self.ak_secret_input.setText(self.aliyun_key_secret)
        self.ak_secret_input.setPlaceholderText("输入阿里云 AccessKey Secret")
        self.ak_secret_input.setEchoMode(QLineEdit.Password)
        self.ak_secret_input.setFont(engine_combo_font)
        self.ak_secret_input.setMinimumHeight(35)
        aliyun_layout.addWidget(self.ak_secret_input)

        aliyun_tip = QLabel("需要开通阿里云文字识别服务并创建AccessKey")
        aliyun_tip_font = QFont()
        aliyun_tip_font.setPointSize(9)
        aliyun_tip.setFont(aliyun_tip_font)
        aliyun_tip.setStyleSheet("color: #666;")
        aliyun_layout.addWidget(aliyun_tip)

        self.aliyun_group.setLayout(aliyun_layout)
        layout.addWidget(self.aliyun_group)

        # 根据当前引擎显示/隐藏阿里云配置
        self.aliyun_group.setVisible(self.ocr_engine == "aliyun")

        layout.addStretch()

        # 按钮
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)

        clean_btn = QPushButton("清理多余括号")
        clean_btn_font = QFont()
        clean_btn_font.setPointSize(11)
        clean_btn_font.setBold(True)
        clean_btn.setFont(clean_btn_font)
        clean_btn.setMinimumHeight(40)
        clean_btn.setStyleSheet("background-color: #FF9800; color: white; border-radius: 3px;")
        clean_btn.clicked.connect(self.clean_brackets)
        button_layout.addWidget(clean_btn)

        button_layout.addStretch()

        ok_btn = QPushButton("确定")
        ok_btn_font = QFont()
        ok_btn_font.setPointSize(12)
        ok_btn_font.setBold(True)
        ok_btn.setFont(ok_btn_font)
        ok_btn.setMinimumHeight(40)
        ok_btn.setMinimumWidth(100)
        ok_btn.setStyleSheet("background-color: #2196F3; color: white; border-radius: 3px;")
        ok_btn.clicked.connect(self.accept_settings)
        button_layout.addWidget(ok_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn_font = QFont()
        cancel_btn_font.setPointSize(12)
        cancel_btn_font.setBold(True)
        cancel_btn.setFont(cancel_btn_font)
        cancel_btn.setMinimumHeight(40)
        cancel_btn.setMinimumWidth(100)
        cancel_btn.setStyleSheet("background-color: #f44336; color: white; border-radius: 3px;")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def clean_brackets(self):
        """清理多余的括号"""
        QMessageBox.information(self, "提示",
                                "请在主窗口中查看替换内容，手动检查是否有多余的括号。\n\n建议在编辑器中禁用自动补全括号功能。")

    def toggle_autostart_setting(self):
        """切换开机自启设置"""
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_WRITE)

            if not self.autostart_enabled:
                # 启用开机自启
                # 直接获取exe路径，不依赖全局变量
                if getattr(sys, 'frozen', False):
                    # PyInstaller打包的exe
                    app_path = sys.executable
                elif sys.argv[0].lower().endswith('.exe'):
                    # 直接运行exe
                    app_path = os.path.abspath(sys.argv[0])
                else:
                    # Python脚本
                    app_path = os.path.abspath(__file__)

                app_path = os.path.abspath(app_path)

                if app_path.lower().endswith('.exe'):
                    # exe程序
                    cmd = f'"{app_path}"'
                else:
                    # Python脚本
                    cmd = f'python "{app_path}"'

                winreg.SetValueEx(key, "TextReplacer", 0, winreg.REG_SZ, cmd)
                self.autostart_enabled = True
                self.autostart_btn.setText("禁用")
                self.autostart_btn.setStyleSheet("background-color: #4CAF50; color: white; border-radius: 3px;")
            else:
                # 禁用开机自启
                try:
                    winreg.DeleteValue(key, "TextReplacer")
                    self.autostart_enabled = False
                    self.autostart_btn.setText("启用")
                    self.autostart_btn.setStyleSheet("background-color: #f44336; color: white; border-radius: 3px;")
                except:
                    pass

            winreg.CloseKey(key)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"设置开机自启失败: {e}")

    def accept_settings(self):
        self.tab_spaces = self.spin_box.value()
        self.ocr_shortcut = self.ocr_shortcut_input.text().strip()
        if not self.ocr_shortcut:
            self.ocr_shortcut = "F2"
        self.ocr_engine = self.engine_combo.currentData()
        self.aliyun_key_id = self.ak_id_input.text().strip()
        self.aliyun_key_secret = self.ak_secret_input.text().strip()

        # 校验阿里云配置
        if self.ocr_engine == "aliyun" and (not self.aliyun_key_id or not self.aliyun_key_secret):
            QMessageBox.warning(self, "提示", "选择阿里云OCR时，AccessKey ID 和 Secret 不能为空")
            return

        log(f"[设置] Tab: {self.tab_spaces}, OCR快捷键: {self.ocr_shortcut}, 引擎: {self.ocr_engine}")
        self.accept()

    def on_engine_changed(self, index):
        """引擎切换时显示/隐藏阿里云配置"""
        engine = self.engine_combo.currentData()
        self.aliyun_group.setVisible(engine == "aliyun")


class AddReplacementDialog(QDialog):
    """添加替换词的对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加替换词")
        self.setGeometry(200, 200, 600, 480)
        self.trigger = None
        self.replacement = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        # 触发词
        label1 = QLabel("触发词:")
        label1_font = QFont()
        label1_font.setPointSize(12)
        label1.setFont(label1_font)
        layout.addWidget(label1)

        self.trigger_input = QLineEdit()
        self.trigger_input.setPlaceholderText("输入要替换的词")
        trigger_font = QFont()
        trigger_font.setPointSize(13)
        self.trigger_input.setFont(trigger_font)
        self.trigger_input.setMinimumHeight(40)
        layout.addWidget(self.trigger_input)

        # 替换内容
        label2 = QLabel("替换内容 (支持多行):")
        label2_font = QFont()
        label2_font.setPointSize(12)
        label2.setFont(label2_font)
        layout.addWidget(label2)

        self.replacement_input = QTextEdit()
        self.replacement_input.setPlaceholderText("输入替换后的内容，支持多行")
        replacement_font = QFont()
        replacement_font.setPointSize(13)
        self.replacement_input.setFont(replacement_font)
        self.replacement_input.setMinimumHeight(150)
        layout.addWidget(self.replacement_input)

        # 提示信息
        tip = QLabel("[TIP] 提示: 如果输入时多出括号，请在编辑器中禁用自动补全功能")
        tip_font = QFont()
        tip_font.setPointSize(10)
        tip.setFont(tip_font)
        tip.setStyleSheet("color: #FF9800; background-color: #FFF3E0; padding: 8px; border-radius: 3px;")
        layout.addWidget(tip)

        # 按钮
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)

        ok_btn = QPushButton("确定")
        ok_btn_font = QFont()
        ok_btn_font.setPointSize(12)
        ok_btn_font.setBold(True)
        ok_btn.setFont(ok_btn_font)
        ok_btn.setMinimumHeight(40)
        ok_btn.setMinimumWidth(100)
        ok_btn.setStyleSheet("background-color: #4CAF50; color: white; border-radius: 3px;")
        ok_btn.clicked.connect(self.accept_input)
        button_layout.addWidget(ok_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn_font = QFont()
        cancel_btn_font.setPointSize(12)
        cancel_btn_font.setBold(True)
        cancel_btn.setFont(cancel_btn_font)
        cancel_btn.setMinimumHeight(40)
        cancel_btn.setMinimumWidth(100)
        cancel_btn.setStyleSheet("background-color: #f44336; color: white; border-radius: 3px;")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def accept_input(self):
        trigger = self.trigger_input.text().strip()
        replacement = self.replacement_input.toPlainText()

        if not trigger or not replacement:
            QMessageBox.warning(self, "提示", "触发词和替换内容不能为空")
            return

        self.trigger = trigger
        self.replacement = replacement
        self.accept()


class TextReplacerApp(QMainWindow):
    # 定义信号
    ocr_finished_signal = pyqtSignal(str)
    ocr_error_signal = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.replacements = {}
        self.config_file = "replacements.json"
        self.settings_file = "settings1.json"
        self.tab_spaces = 4
        self.ocr_shortcut = "Ctrl+Shift+A"  # 默认OCR快捷键
        self.ocr_engine = "easyocr"  # 识别引擎: easyocr / aliyun
        self.aliyun_key_id = ""
        self.aliyun_key_secret = ""
        self.listener_thread = None
        self.ocr_thread = None
        self.screenshot_widget = None
        self.ocr_hotkey_listener = None  # OCR全局热键监听器

        # 连接信号
        self.ocr_finished_signal.connect(self.on_ocr_finished)
        self.ocr_error_signal.connect(self.on_ocr_error)

        self.load_settings()
        self.init_ui()
        self.setup_tray()
        self.setup_ocr_shortcut()
        self.load_replacements()
        self.start_listener()

    def setup_ocr_shortcut(self):
        """设置OCR全局快捷键"""
        # 停止旧的监听器
        if hasattr(self, 'ocr_hotkey_listener') and self.ocr_hotkey_listener:
            try:
                self.ocr_hotkey_listener.stop()
            except:
                pass

        try:
            from pynput.keyboard import Key, Listener

            parts = [p.strip().lower() for p in self.ocr_shortcut.split('+')]
            modifiers = set()
            main_key = None

            for part in parts:
                if part == 'ctrl':
                    modifiers.add(Key.ctrl_l)
                    modifiers.add(Key.ctrl_r)
                elif part == 'shift':
                    modifiers.add(Key.shift)
                    modifiers.add(Key.shift_r)
                elif part == 'alt':
                    modifiers.add(Key.alt_l)
                    modifiers.add(Key.alt_r)
                elif part.startswith('f') and len(part) <= 3:
                    try:
                        f_num = int(part[1:])
                        if 1 <= f_num <= 12:
                            main_key = getattr(Key, f'f{f_num}')
                    except:
                        pass
                elif len(part) == 1:
                    from pynput.keyboard import KeyCode
                    main_key = KeyCode.from_char(part)

            if main_key is None:
                raise ValueError(f"无法解析快捷键: {self.ocr_shortcut}")

            current_keys = set()

            def on_press(key):
                current_keys.add(key)
                # 检查主键是否被按下
                if main_key in current_keys:
                    # 如果没有修饰键，直接触发
                    if not modifiers:
                        self.trigger_ocr_screenshot()
                    # 如果有修饰键，检查是否所有修饰键都被按下
                    else:
                        has_all_modifiers = any(m in current_keys for m in modifiers)
                        if has_all_modifiers:
                            self.trigger_ocr_screenshot()

            def on_release(key):
                try:
                    current_keys.discard(key)
                except:
                    pass

            self.ocr_hotkey_listener = Listener(on_press=on_press, on_release=on_release)
            self.ocr_hotkey_listener.start()
            log(f"[OK] OCR全局快捷键已设置: {self.ocr_shortcut}")

        except Exception as e:
            log(f"[ERROR] 设置OCR快捷键失败: {e}")
            try:
                if hasattr(self, 'ocr_shortcut_key'):
                    self.ocr_shortcut_key.deleteLater()
                self.ocr_shortcut_key = QShortcut(QKeySequence(self.ocr_shortcut), self)
                self.ocr_shortcut_key.activated.connect(self.start_ocr_screenshot)
            except:
                pass

    def trigger_ocr_screenshot(self):
        """触发OCR截图（从全局热键调用）"""
        # 防止重复触发
        if hasattr(self, '_ocr_triggering') and self._ocr_triggering:
            return

        self._ocr_triggering = True
        try:
            # 使用QTimer在主线程中执行
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(0, self.start_ocr_screenshot)
            # 延迟重置标志，防止快速重复触发
            QTimer.singleShot(500, self._reset_ocr_trigger_flag)
        except Exception as e:
            log(f"触发OCR截图失败: {e}")
            self._ocr_triggering = False

    def _reset_ocr_trigger_flag(self):
        """重置OCR触发标志"""
        self._ocr_triggering = False

    def setup_tray(self):
        """设置系统托盘"""
        self.tray_icon = QSystemTrayIcon(self)

        # 创建托盘菜单
        tray_menu = QMenu()

        show_action = tray_menu.addAction("显示")
        show_action.triggered.connect(self.show_window)

        hide_action = tray_menu.addAction("隐藏")
        hide_action.triggered.connect(self.hide_window)

        tray_menu.addSeparator()

        ocr_action = tray_menu.addAction("OCR截图识别 (Ctrl+Shift+A)")
        ocr_action.triggered.connect(self.start_ocr_screenshot)

        tray_menu.addSeparator()

        autostart_action = tray_menu.addAction("开机自启")
        autostart_action.setCheckable(True)
        autostart_action.setChecked(self.is_autostart_enabled())
        autostart_action.triggered.connect(self.toggle_autostart)
        self.autostart_action = autostart_action

        tray_menu.addSeparator()

        exit_action = tray_menu.addAction("退出")
        exit_action.triggered.connect(self.exit_app)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.on_tray_icon_activated)
        self.tray_icon.show()

        self.set_tray_icon()

    def start_ocr_screenshot(self):
        """开始OCR截图"""
        try:
            # 先隐藏主窗口
            was_visible = self.isVisible()
            if was_visible:
                self.hide()

            # 等待窗口隐藏
            QApplication.processEvents()
            time.sleep(0.2)

            # 截取全屏（QPixmap）
            screen = QApplication.primaryScreen()
            screenshot_pixmap = screen.grabWindow(0)

            # 显示选择界面（传递QPixmap）
            self.screenshot_widget = ScreenshotWidget(screenshot_pixmap)
            self.screenshot_widget.screenshot_taken.connect(self.on_screenshot_taken)
            self.screenshot_widget.show()

            # 不再自动恢复主窗口显示（只显示OCR结果窗口）
        except Exception as e:
            QMessageBox.critical(self, "错误", f"启动截图失败: {e}")
            if was_visible:
                self.show()

    def on_screenshot_taken(self, image):
        """截图完成，开始OCR识别"""
        log(f"on_screenshot_taken被调用，图片大小: {image.size}")
        try:
            # 显示处理中提示
            self.statusBar().showMessage("正在识别文字...")

            # 截图后隐藏主窗口，仅显示OCR结果弹窗
            self.hide()
            QApplication.processEvents()
            
            # 保存图像到临时文件
            # 重要：创建临时目录并保存引用，防止被垃圾回收
            import tempfile
            temp_dir = tempfile.TemporaryDirectory()
            image_path = os.path.join(temp_dir.name, "screenshot.png")
            
            # 确保图像以UTF-8编码保存
            image.save(image_path, "PNG")
            log(f"截图已保存到: {image_path}")
            
            # 保存临时目录引用，防止被垃圾回收
            self.ocr_temp_dir = temp_dir
            
            # 创建OCR线程
            self.ocr_thread = OCRThread(
                image_path,
                engine=self.ocr_engine,
                aliyun_key_id=self.aliyun_key_id,
                aliyun_key_secret=self.aliyun_key_secret
            )
            self.ocr_thread.finished.connect(self.on_ocr_finished)
            self.ocr_thread.error.connect(self.on_ocr_error)
            self.ocr_thread.finished.connect(lambda: self._reset_ocr_flag())
            self.ocr_thread.error.connect(lambda: self._reset_ocr_flag())
            self.ocr_thread.start()
            
        except Exception as e:
            log(f"启动OCR失败: {e}")
            import traceback
            traceback.print_exc()
            self.on_ocr_error(f"启动OCR失败: {e}")
            # 重置标志
            self._ocr_triggering = False
            # 清理临时目录
            try:
                if hasattr(self, 'ocr_temp_dir') and self.ocr_temp_dir:
                    self.ocr_temp_dir.cleanup()
                    self.ocr_temp_dir = None
            except:
                pass

    def _reset_ocr_flag(self):
        """重置OCR触发标志"""
        log("OCR标志已重置")
        self._ocr_triggering = False
        # 延迟清理临时目录
        self._schedule_cleanup()

    def _schedule_cleanup(self):
        """在主线程中调度清理"""
        try:
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(500, self._cleanup_ocr_temp_dir)
        except:
            # 如果 QTimer 失败，直接清理
            self._cleanup_ocr_temp_dir()

    def _cleanup_ocr_temp_dir(self):
        """清理OCR临时目录"""
        try:
            if hasattr(self, 'ocr_temp_dir') and self.ocr_temp_dir:
                self.ocr_temp_dir.cleanup()
                self.ocr_temp_dir = None
                log("OCR临时目录已清理")
        except Exception as e:
            log(f"清理临时目录失败: {e}")

    def on_ocr_finished(self, text):
        """OCR识别完成：弹出可编辑文本框"""
        log(f"on_ocr_finished被调用，文字长度: {len(text)}")
        self.statusBar().showMessage("识别完成", 2000)

        if not text:
            QMessageBox.warning(self, "提示", "未识别到文字")
            return

        try:
            # 弹出可编辑对话框（非模态，防止阻塞）
            dlg = OcrEditDialog(text, parent=self)
            dlg.show()  # 使用 show() 而不是 exec_()，防止阻塞
            
            # 连接对话框关闭信号
            dlg.finished.connect(lambda result: self._on_ocr_dialog_finished(dlg, result))
        except Exception as e:
            log(f"显示OCR结果对话框失败: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "错误", f"显示结果失败: {e}")

    def _on_ocr_dialog_finished(self, dlg, result):
        """OCR结果对话框关闭时的处理"""
        try:
            if result == QDialog.Accepted:
                final_text = dlg.get_text()
                if final_text:
                    pyperclip.copy(final_text)
                    self.statusBar().showMessage("已复制到剪贴板", 2000)
                    log(f"已复制到剪贴板: {final_text[:50]}...")
            else:
                self.statusBar().showMessage("已取消", 2000)
        except Exception as e:
            log(f"处理OCR结果失败: {e}")
        finally:
            # 清理对话框
            try:
                dlg.deleteLater()
            except:
                pass

    def on_ocr_error(self, error):
        """OCR识别错误"""
        log(f"on_ocr_error被调用: {error}")
        self.statusBar().showMessage("识别失败", 2000)
        try:
            # 使用非模态对话框，防止阻塞
            msg = QMessageBox(self)
            msg.setWindowTitle("OCR识别失败")
            msg.setText(f"OCR识别失败: {error}")
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowFlags(msg.windowFlags() | Qt.WindowStaysOnTopHint)
            msg.show()
        except Exception as e:
            log(f"显示错误对话框失败: {e}")

    def on_tray_icon_activated(self, reason):
        """托盘图标被激活"""
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_window()

    def set_window_icon(self):
        """设置窗口图标"""
        from PyQt5.QtGui import QPixmap, QPainter

        # 尝试加载 logo.jpg
        logo_path = None

        # 首先尝试在当前目录
        if os.path.exists("logo.jpg"):
            logo_path = "logo.jpg"
            log(f"[图标] 在当前目录找到 logo.jpg")
        # 然后尝试在程序所在目录
        elif os.path.exists(os.path.join(os.path.dirname(sys.executable), "logo.jpg")):
            logo_path = os.path.join(os.path.dirname(sys.executable), "logo.jpg")
            log(f"[图标] 在程序目录找到 logo.jpg: {logo_path}")
        # 最后尝试在临时目录（PyInstaller打包后）
        else:
            # 检查 PyInstaller 临时目录
            if hasattr(sys, '_MEIPASS'):
                temp_logo = os.path.join(sys._MEIPASS, "logo.jpg")
                if os.path.exists(temp_logo):
                    logo_path = temp_logo
                    log(f"[图标] 在 PyInstaller 临时目录找到 logo.jpg: {logo_path}")

        if logo_path and os.path.exists(logo_path):
            try:
                pixmap = QPixmap(logo_path)
                if not pixmap.isNull():
                    log(f"[图标] 成功加载 logo.jpg，大小: {pixmap.size()}")
                    self.setWindowIcon(QIcon(pixmap))
                    return
                else:
                    log(f"[图标] logo.jpg 加载失败（pixmap 为空）")
            except Exception as e:
                log(f"[图标] 加载 logo.jpg 失败: {e}")
        else:
            log(f"[图标] 未找到 logo.jpg")

        # 如果加载失败，使用默认图标
        log(f"[图标] 使用默认图标")
        pixmap = QPixmap(64, 64)
        pixmap.fill(QColor(76, 175, 80))  # 绿色
        painter = QPainter(pixmap)
        painter.setPen(QColor(255, 255, 255))
        painter.setFont(QFont("Arial", 40, QFont.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignCenter, "T")
        painter.end()
        self.setWindowIcon(QIcon(pixmap))

    def set_tray_icon(self):
        """设置托盘图标"""
        from PyQt5.QtGui import QPixmap, QPainter

        # 尝试加载 logo.jpg
        logo_path = None

        # 首先尝试在当前目录
        if os.path.exists("logo.jpg"):
            logo_path = "logo.jpg"
            log(f"[托盘] 在当前目录找到 logo.jpg")
        # 然后尝试在程序所在目录
        elif os.path.exists(os.path.join(os.path.dirname(sys.executable), "logo.jpg")):
            logo_path = os.path.join(os.path.dirname(sys.executable), "logo.jpg")
            log(f"[托盘] 在程序目录找到 logo.jpg: {logo_path}")
        # 最后尝试在临时目录（PyInstaller打包后）
        else:
            # 检查 PyInstaller 临时目录
            if hasattr(sys, '_MEIPASS'):
                temp_logo = os.path.join(sys._MEIPASS, "logo.jpg")
                if os.path.exists(temp_logo):
                    logo_path = temp_logo
                    log(f"[托盘] 在 PyInstaller 临时目录找到 logo.jpg: {logo_path}")

        if logo_path and os.path.exists(logo_path):
            try:
                pixmap = QPixmap(logo_path)
                if not pixmap.isNull():
                    # 缩放到合适的大小
                    pixmap = pixmap.scaledToWidth(64, Qt.SmoothTransformation)
                    log(f"[托盘] 成功加载 logo.jpg，大小: {pixmap.size()}")
                    self.tray_icon.setIcon(QIcon(pixmap))
                    return
                else:
                    log(f"[托盘] logo.jpg 加载失败（pixmap 为空）")
            except Exception as e:
                log(f"[托盘] 加载 logo.jpg 失败: {e}")
        else:
            log(f"[托盘] 未找到 logo.jpg")

        # 如果加载失败，使用默认图标
        log(f"[托盘] 使用默认图标")
        pixmap = QPixmap(64, 64)
        pixmap.fill(QColor(76, 175, 80))  # 绿色
        painter = QPainter(pixmap)
        painter.setPen(QColor(255, 255, 255))
        painter.setFont(QFont("Arial", 40, QFont.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignCenter, "T")
        painter.end()
        self.tray_icon.setIcon(QIcon(pixmap))

    def show_window(self):
        """显示窗口"""
        self.showNormal()
        self.activateWindow()

    def hide_window(self):
        """隐藏窗口"""
        self.hide()

    def is_autostart_enabled(self):
        """检查开机自启是否启用"""
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Run")
            winreg.QueryValueEx(key, "TextReplacer")
            winreg.CloseKey(key)
            return True
        except:
            return False

    def toggle_autostart(self):
        """切换开机自启"""
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_WRITE)

            if self.autostart_action.isChecked():
                # 启用开机自启
                # 直接获取exe路径，不依赖全局变量
                if getattr(sys, 'frozen', False):
                    # PyInstaller打包的exe
                    app_path = sys.executable
                elif sys.argv[0].lower().endswith('.exe'):
                    # 直接运行exe
                    app_path = os.path.abspath(sys.argv[0])
                else:
                    # Python脚本
                    app_path = os.path.abspath(__file__)

                app_path = os.path.abspath(app_path)

                if app_path.lower().endswith('.exe'):
                    # exe程序
                    cmd = f'"{app_path}"'
                    log(f"[开机自启] 设置exe程序: {cmd}")
                else:
                    # Python脚本
                    cmd = f'"{sys.executable}" "{app_path}"'
                    log(f"[开机自启] 设置Python脚本: {cmd}")

                winreg.SetValueEx(key, "TextReplacer", 0, winreg.REG_SZ, cmd)
                log(f"[开机自启] 注册表已更新")
                QMessageBox.information(self, "成功", f"已启用开机自启\n命令: {cmd}")
            else:
                # 禁用开机自启
                try:
                    winreg.DeleteValue(key, "TextReplacer")
                    log(f"[开机自启] 已删除注册表项")
                    QMessageBox.information(self, "成功", "已禁用开机自启")
                except Exception as e:
                    log(f"[开机自启] 删除失败: {e}")
                    pass

            winreg.CloseKey(key)
        except Exception as e:
            log(f"[开机自启] 错误: {e}")
            QMessageBox.critical(self, "错误", f"设置开机自启失败: {e}")
            self.autostart_action.setChecked(not self.autostart_action.isChecked())

    def exit_app(self):
        """退出应用"""
        self.save_replacements()
        self.save_settings()
        if self.listener_thread:
            self.listener_thread.stop()
        # 停止OCR热键监听器
        if hasattr(self, 'ocr_hotkey_listener') and self.ocr_hotkey_listener:
            try:
                self.ocr_hotkey_listener.stop()
            except:
                pass
        QApplication.quit()

    def changeEvent(self, event):
        """处理窗口事件"""
        if event.type() == QEvent.WindowStateChange:
            if self.windowState() & Qt.WindowMinimized:
                self.hide()
                event.ignore()
        super().changeEvent(event)

    def init_ui(self):
        self.setWindowTitle("文本自动替换工具")
        self.setGeometry(100, 100, 1200, 800)

        # 设置窗口图标
        self.set_window_icon()

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout()
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)

        # 标题
        title = QLabel("文本自动替换工具")
        title_font = QFont()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        main_layout.addWidget(title)

        # 说明
        info = QLabel("添加触发词和替换内容，在任何程序中输入触发词后会自动替换为对应内容")
        info_font = QFont()
        info_font.setPointSize(12)
        info.setFont(info_font)
        main_layout.addWidget(info)

        # 状态标签
        self.status_label = QLabel("监听状态: 运行中")
        status_font = QFont()
        status_font.setPointSize(11)
        self.status_label.setFont(status_font)
        self.status_label.setStyleSheet("color: #4CAF50; font-weight: bold;")
        main_layout.addWidget(self.status_label)

        # 按钮区域
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        add_btn = QPushButton("+ 添加替换词")
        add_btn_font = QFont()
        add_btn_font.setPointSize(12)
        add_btn_font.setBold(True)
        add_btn.setFont(add_btn_font)
        add_btn.setMinimumHeight(45)
        add_btn.setMinimumWidth(150)
        add_btn.setStyleSheet("background-color: #4CAF50; color: white; border-radius: 3px;")
        add_btn.clicked.connect(self.add_replacement)
        button_layout.addWidget(add_btn)

        export_btn = QPushButton("导出")
        export_btn_font = QFont()
        export_btn_font.setPointSize(12)
        export_btn_font.setBold(True)
        export_btn.setFont(export_btn_font)
        export_btn.setMinimumHeight(45)
        export_btn.setMinimumWidth(100)
        export_btn.setStyleSheet("background-color: #FF9800; color: white; border-radius: 3px;")
        export_btn.clicked.connect(self.export_replacements)
        button_layout.addWidget(export_btn)

        import_btn = QPushButton("导入")
        import_btn_font = QFont()
        import_btn_font.setPointSize(12)
        import_btn_font.setBold(True)
        import_btn.setFont(import_btn_font)
        import_btn.setMinimumHeight(45)
        import_btn.setMinimumWidth(100)
        import_btn.setStyleSheet("background-color: #FF9800; color: white; border-radius: 3px;")
        import_btn.clicked.connect(self.import_replacements)
        button_layout.addWidget(import_btn)

        settings_btn = QPushButton("设置")
        settings_btn_font = QFont()
        settings_btn_font.setPointSize(12)
        settings_btn_font.setBold(True)
        settings_btn.setFont(settings_btn_font)
        settings_btn.setMinimumHeight(45)
        settings_btn.setMinimumWidth(100)
        settings_btn.setStyleSheet("background-color: #607D8B; color: white; border-radius: 3px;")
        settings_btn.clicked.connect(self.open_settings)
        button_layout.addWidget(settings_btn)

        button_layout.addStretch()
        main_layout.addLayout(button_layout)

        # 表格
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["触发词", "替换内容", "操作"])
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 650)
        self.table.setColumnWidth(2, 250)

        header_font = QFont()
        header_font.setPointSize(13)
        header_font.setBold(True)
        self.table.horizontalHeader().setFont(header_font)
        self.table.horizontalHeader().setStretchLastSection(True)

        self.table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd;
                border-radius: 3px;
                gridline-color: #ddd;
            }
            QHeaderView::section {
                background-color: #f5f5f5;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
            QTableWidget::item {
                padding: 8px;
            }
        """)
        main_layout.addWidget(self.table, 1)

        central_widget.setLayout(main_layout)

        central_widget.setStyleSheet("""
            QMainWindow {
                background-color: #f9f9f9;
            }
            QLineEdit {
                padding: 6px;
                border: 1px solid #ddd;
                border-radius: 3px;
            }
            QTextEdit {
                padding: 6px;
                border: 1px solid #ddd;
                border-radius: 3px;
            }
            QPushButton {
                border: none;
                border-radius: 3px;
                font-weight: bold;
            }
            QPushButton:hover {
                opacity: 0.9;
            }
        """)

    def add_replacement(self):
        try:
            dialog = AddReplacementDialog(self)
            if dialog.exec_() == QDialog.Accepted:
                trigger = dialog.trigger
                replacement = dialog.replacement

                if trigger in self.replacements:
                    QMessageBox.warning(self, "提示", "该触发词已存在，请修改后重试")
                    return

                self.replacements[trigger] = replacement
                self.refresh_table()
                self.save_replacements()
                self.restart_listener()
                QMessageBox.information(self, "成功", f"已添加: {trigger}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"添加失败: {str(e)}")

    def refresh_table(self):
        self.table.setRowCount(0)
        for idx, (trigger, replacement) in enumerate(self.replacements.items()):
            self.table.insertRow(idx)
            self.table.setRowHeight(idx, 50)

            item1 = QTableWidgetItem(trigger)
            item1_font = QFont()
            item1_font.setPointSize(12)
            item1.setFont(item1_font)
            self.table.setItem(idx, 0, item1)

            display_text = replacement.replace('\n', ' ')
            if len(display_text) > 100:
                display_text = display_text[:100] + "..."
            item2 = QTableWidgetItem(display_text)
            item2_font = QFont()
            item2_font.setPointSize(12)
            item2.setFont(item2_font)
            item2.setToolTip(replacement)
            self.table.setItem(idx, 1, item2)

            btn_layout = QHBoxLayout()
            btn_layout.setContentsMargins(3, 3, 3, 3)
            btn_layout.setSpacing(3)

            view_btn = QPushButton("查看")
            view_btn_font = QFont()
            view_btn_font.setPointSize(11)
            view_btn_font.setBold(True)
            view_btn.setFont(view_btn_font)
            view_btn.setStyleSheet("background-color: #9C27B0; color: white; border-radius: 3px;")
            view_btn.clicked.connect(lambda checked, t=trigger, r=replacement: self.view_replacement(t, r))

            edit_btn = QPushButton("编辑")
            edit_btn_font = QFont()
            edit_btn_font.setPointSize(11)
            edit_btn_font.setBold(True)
            edit_btn.setFont(edit_btn_font)
            edit_btn.setStyleSheet("background-color: #2196F3; color: white; border-radius: 3px;")
            edit_btn.clicked.connect(lambda checked, t=trigger: self.edit_replacement(t))

            delete_btn = QPushButton("删除")
            delete_btn_font = QFont()
            delete_btn_font.setPointSize(11)
            delete_btn_font.setBold(True)
            delete_btn.setFont(delete_btn_font)
            delete_btn.setStyleSheet("background-color: #f44336; color: white; border-radius: 3px;")
            delete_btn.clicked.connect(lambda checked, t=trigger: self.delete_replacement(t))

            btn_widget = QWidget()
            btn_layout.addWidget(view_btn)
            btn_layout.addWidget(edit_btn)
            btn_layout.addWidget(delete_btn)
            btn_widget.setLayout(btn_layout)
            self.table.setCellWidget(idx, 2, btn_widget)

    def view_replacement(self, trigger, replacement):
        """查看替换内容的详细信息"""
        msg = QMessageBox(self)
        msg.setWindowTitle("查看替换内容")

        # 显示字符统计
        char_count = len(replacement)
        line_count = replacement.count('\n') + 1

        info_text = f"触发词: {trigger}\n"
        info_text += f"字符数: {char_count}\n"
        info_text += f"行数: {line_count}\n\n"
        info_text += "替换内容:"

        msg.setText(info_text)
        msg.setDetailedText(replacement)
        msg.setIcon(QMessageBox.Information)
        msg.exec_()

    def edit_replacement(self, trigger):
        try:
            dialog = AddReplacementDialog(self)
            dialog.trigger_input.setText(trigger)
            dialog.replacement_input.setPlainText(self.replacements[trigger])

            if dialog.exec_() == QDialog.Accepted:
                new_trigger = dialog.trigger
                new_replacement = dialog.replacement

                if new_trigger != trigger and new_trigger in self.replacements:
                    QMessageBox.warning(self, "提示", "该触发词已存在，请修改后重试")
                    return

                del self.replacements[trigger]
                self.replacements[new_trigger] = new_replacement
                self.refresh_table()
                self.save_replacements()
                self.restart_listener()
                QMessageBox.information(self, "成功", "已更新")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"编辑失败: {str(e)}")

    def open_settings(self):
        """打开设置对话框"""
        dialog = SettingsDialog(
            self.tab_spaces, self.ocr_shortcut,
            self.ocr_engine, self.aliyun_key_id, self.aliyun_key_secret,
            self
        )
        if dialog.exec_() == QDialog.Accepted:
            self.tab_spaces = dialog.tab_spaces
            new_ocr_shortcut = dialog.ocr_shortcut
            self.ocr_engine = dialog.ocr_engine
            self.aliyun_key_id = dialog.aliyun_key_id
            self.aliyun_key_secret = dialog.aliyun_key_secret

            # 如果OCR快捷键改变，更新快捷键
            if new_ocr_shortcut != self.ocr_shortcut:
                self.ocr_shortcut = new_ocr_shortcut
                self.setup_ocr_shortcut()

            engine_name = "EasyOCR（本地）" if self.ocr_engine == "easyocr" else "阿里云OCR（云端）"
            QMessageBox.information(self, "成功",
                                    f"设置已保存\n识别引擎: {engine_name}\nOCR快捷键: {self.ocr_shortcut}")

            self.save_settings()
            self.restart_listener()

    def save_settings(self):
        """保存设置"""
        try:
            settings = {
                "tab_spaces": self.tab_spaces,
                "ocr_shortcut": self.ocr_shortcut,
                "ocr_engine": self.ocr_engine,
                "aliyun_key_id": self.aliyun_key_id,
                "aliyun_key_secret": self.aliyun_key_secret
            }
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
        except Exception as e:
            log(f"保存设置失败: {e}")

    def load_settings(self):
        """加载设置"""
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                    self.tab_spaces = settings.get("tab_spaces", 4)
                    self.ocr_shortcut = settings.get("ocr_shortcut", "Ctrl+Shift+A")
                    self.ocr_engine = settings.get("ocr_engine", "easyocr")
                    self.aliyun_key_id = settings.get("aliyun_key_id", "")
                    self.aliyun_key_secret = settings.get("aliyun_key_secret", "")
            except Exception as e:
                log(f"加载设置失败: {e}")

    def delete_replacement(self, trigger):
        reply = QMessageBox.question(self, "确认删除", f"确定要删除 '{trigger}' 吗?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            if trigger in self.replacements:
                del self.replacements[trigger]
                self.refresh_table()
                self.save_replacements()
                self.restart_listener()
                QMessageBox.information(self, "成功", "替换词已删除")

    def save_replacements(self):
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.replacements, f, ensure_ascii=False, indent=2)
        except Exception as e:
            log(f"保存失败: {e}")

    def load_replacements(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.replacements = json.load(f)
                self.refresh_table()
            except Exception as e:
                log(f"加载配置失败: {e}")

    def export_replacements(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "导出配置", "", "JSON文件 (*.json)")
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(self.replacements, f, ensure_ascii=False, indent=2)
                QMessageBox.information(self, "成功", "配置已导出")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导出失败: {e}")

    def import_replacements(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "导入配置", "", "JSON文件 (*.json)")
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    imported = json.load(f)
                self.replacements.update(imported)
                self.refresh_table()
                self.save_replacements()
                self.restart_listener()
                QMessageBox.information(self, "成功", "配置已导入")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导入失败: {e}")

    def start_listener(self):
        try:
            if self.listener_thread is None or not self.listener_thread.isRunning():
                self.listener_thread = GlobalKeyListener(self.replacements, self.tab_spaces)
                self.listener_thread.daemon = True
                self.listener_thread.start()
                if hasattr(self, 'status_label'):
                    self.status_label.setText(f"监听状态: 运行中 (共{len(self.replacements)}个触发词)")
                    self.status_label.setStyleSheet("color: #4CAF50; font-weight: bold;")
                log(f"监听器已启动，触发词列表: {list(self.replacements.keys())}")
        except Exception as e:
            log(f"启动监听器失败: {e}")
            if hasattr(self, 'status_label'):
                self.status_label.setText("监听状态: 启动失败")
                self.status_label.setStyleSheet("color: #f44336; font-weight: bold;")

    def restart_listener(self):
        """重启监听器 - 只更新配置，不重启线程"""
        try:
            if self.listener_thread and self.listener_thread.isRunning():
                # 直接更新监听器的替换词典
                self.listener_thread.update_replacements(self.replacements)
                if hasattr(self, 'status_label'):
                    self.status_label.setText(f"监听状态: 运行中 (共{len(self.replacements)}个触发词)")
            else:
                # 如果监听器未运行，则启动
                self.start_listener()
        except Exception as e:
            log(f"更新监听器时出错: {e}")
            self.start_listener()

    def closeEvent(self, event):
        """关闭窗口事件"""
        # 最小化到托盘而不是关闭
        self.hide()
        event.ignore()


if __name__ == '__main__':
    # 防止 PyInstaller 多进程问题
    import multiprocessing

    multiprocessing.freeze_support()

    # 每次启动清空日志
    try:
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write("")
    except:
        pass

    # 单实例检查 - 使用Windows互斥体
    import ctypes

    # 创建唯一的互斥体名称
    MUTEX_NAME = "Global\\TextReplacer_SingleInstance_Mutex"

    # 尝试创建互斥体
    try:
        # 使用ctypes调用Windows API创建互斥体
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)

        # 检查互斥体是否已存在
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            log("检测到程序已在运行，退出")
            sys.exit(0)
    except Exception as e:
        log(f"互斥体检查失败: {e}")

    # 设置全局APP_PATH
    # 尝试多种方法获取exe路径
    debug_info = []
    debug_info.append(f"sys.frozen: {getattr(sys, 'frozen', False)}")
    debug_info.append(f"sys.executable: {sys.executable}")
    debug_info.append(f"sys.argv[0]: {sys.argv[0]}")
    debug_info.append(f"__file__: {__file__}")

    if getattr(sys, 'frozen', False):
        # PyInstaller打包的exe
        # sys.executable 在PyInstaller中指向临时目录的python.exe
        # 我们需要从sys.argv[0]或其他方式获取exe路径
        # 最可靠的方法是：exe文件名通常是"文本自动替换工具.exe"
        exe_dir = os.path.dirname(sys.executable)
        exe_name = "文本自动替换工具.exe"
        APP_PATH = os.path.join(exe_dir, exe_name)

        # 如果找不到，尝试从sys.argv[0]获取
        if not os.path.exists(APP_PATH):
            APP_PATH = os.path.abspath(sys.argv[0])
            if not APP_PATH.lower().endswith('.exe'):
                # 如果还是不对，尝试找到exe文件
                for root, dirs, files in os.walk(os.path.dirname(sys.executable)):
                    for f in files:
                        if f.endswith('.exe'):
                            APP_PATH = os.path.join(root, f)
                            break
                    if APP_PATH.lower().endswith('.exe'):
                        break
    elif sys.argv[0].lower().endswith('.exe'):
        # 直接运行exe
        APP_PATH = os.path.abspath(sys.argv[0])
    else:
        # Python脚本
        APP_PATH = os.path.abspath(__file__)

    APP_PATH = os.path.abspath(APP_PATH)
    debug_info.append(f"最终APP_PATH: {APP_PATH}")
    debug_info.append(f"APP_PATH exists: {os.path.exists(APP_PATH)}")

    # 写入日志文件
    try:
        with open("debug.log", "w", encoding="utf-8") as f:
            f.write("\n".join(debug_info))
    except:
        pass

    log("\n".join(debug_info))

    app = QApplication(sys.argv)
    # 主窗口隐藏时也不退出（托盘/快捷键仍可用）
    app.setQuitOnLastWindowClosed(False)
    window = TextReplacerApp()
    window.show()
    sys.exit(app.exec_())