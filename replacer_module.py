"""
文本替换模块
负责全局快捷键监听和文本替换功能
"""
import time
import threading
from pynput import keyboard
from pynput.keyboard import Controller, Key
import pyperclip


def log(msg):
    """写入日志"""
    try:
        with open("app.log", "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except:
        pass


class GlobalKeyListener(threading.Thread):
    """全局快捷键监听线程"""

    def __init__(self, replacements, tab_spaces=4):
        super().__init__()
        self.replacements = replacements
        self.tab_spaces = tab_spaces
        self.running = True
        self.buffer = ""
        self.last_key_time = time.time()
        self.buffer_timeout = 3.0
        self.keyboard_controller = Controller()
        self.is_replacing = False
        self.last_replacement_time = 0
        self.listener = None
        self.current_window = None
        self.update_current_window()

    def update_current_window(self):
        """更新当前活动窗口"""
        try:
            import ctypes
            self.current_window = ctypes.windll.user32.GetForegroundWindow()
        except:
            self.current_window = None

    def check_window_changed(self):
        """检查窗口是否切换"""
        try:
            import ctypes
            new_window = ctypes.windll.user32.GetForegroundWindow()
            if new_window != self.current_window:
                self.current_window = new_window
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

                # 检查窗口是否切换
                if self.check_window_changed():
                    log(f"窗口已切换到: {self.current_window}")

                # 处理退格键
                if key == keyboard.Key.backspace:
                    if len(self.buffer) > 0:
                        self.buffer = self.buffer[:-1]
                        log(f"退格，缓冲区: '{self.buffer}'")
                    self.last_key_time = current_time
                    return

                # 处理回车键
                if key == keyboard.Key.enter:
                    log("回车，清空缓冲区")
                    self.buffer = ""
                    self.last_key_time = current_time
                    return

                # 处理Tab键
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
                            self.buffer = ""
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

    def stop(self):
        self.running = False
        try:
            if self.listener:
                self.listener.stop()
        except:
            pass
