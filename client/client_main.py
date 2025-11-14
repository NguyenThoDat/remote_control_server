# client/client_main.py
import socket
import threading
import time
import psutil
import platform
from mss import mss
from PIL import Image
import io
import base64
import os
import sys

# Add parent directory (source) to sys.path so 'common' package can be imported
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from common.protocol import create_message, parse_message
from client.keylogger import KeyLogger
from client.file_handler import list_files, read_file_chunked, write_file_chunked, delete_file
from client.remote_control import RemoteController  # NEW

SERVER_IP = "127.0.0.1"
SERVER_PORT = 54321
CLIENT_ID = "pc-002"
TOKEN = "secret123"

keylogger = None
remote_controller = None  # NEW
upload_buffer = {}


def get_sysinfo():
    return {
        "os": platform.system(),
        "version": platform.version(),
        "cpu": psutil.cpu_percent(),
        "ram": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage('/').percent
    }


def take_screenshot():
    with mss() as sct:
        monitor = sct.monitors[1]
        img = sct.grab(monitor)
        pil_img = Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")
        buf = io.BytesIO()
        pil_img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode('utf-8')


def send_heartbeat(conn):
    while True:
        try:
            msg = create_message("HEARTBEAT", "PING", {}, CLIENT_ID)
            conn.send(msg.encode('utf-8'))
            time.sleep(10)
        except:
            break


def receive_loop(conn):
    buffer = ""
    while True:
        try:
            data = conn.recv(4096).decode('utf-8')
            if not data:
                break
            buffer += data
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                if not line.strip():
                    continue
                msg = parse_message(line)
                handle_command(msg, conn)
        except:
            break
    print("[CLIENT] Mất kết nối")


def handle_command(msg: dict, conn):
    global keylogger, remote_controller
    action = msg.get("action")

    # ===== EXISTING COMMANDS (giữ nguyên) =====
    if action == "SYSINFO":
        info = get_sysinfo()
        resp = create_message("DATA", "SYSINFO", info, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "SCREENSHOT":
        img_b64 = take_screenshot()
        resp = create_message("DATA", "SCREENSHOT", {"img": img_b64}, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "KEYLOG_START":
        if keylogger is None or not keylogger.running:
            keylogger = KeyLogger(CLIENT_ID, conn.send)
            keylogger.start()
            print("[KEYLOGGER] Bắt đầu ghi phím...")
        else:
            print("[KEYLOGGER] Đã đang chạy")

    elif action == "KEYLOG_STOP":
        if keylogger and keylogger.running:
            keylogger.stop()
            keylogger = None
            print("[KEYLOGGER] Đã dừng ghi phím")

    elif action == "LIST_FILES":
        path = msg.get("data", {}).get("path", ".")
        result = list_files(path)
        resp = create_message("DATA", "FILE_LIST", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "DOWNLOAD_FILE":
        filepath = msg.get("data", {}).get("path")
        if filepath:
            for chunk_id, b64_data in read_file_chunked(filepath):
                resp = create_message("DATA", "FILE_CHUNK", {
                    "path": filepath,
                    "chunk_id": chunk_id,
                    "data": b64_data
                }, CLIENT_ID)
                conn.send(resp.encode('utf-8'))
                if chunk_id == -1:
                    break

    elif action == "UPLOAD_CHUNK":
        path = msg.get("data", {}).get("path")
        chunk_id = msg.get("data", {}).get("chunk_id")
        data = msg.get("data", {}).get("data")
        if CLIENT_ID not in upload_buffer:
            upload_buffer[CLIENT_ID] = []
        upload_buffer[CLIENT_ID].append((chunk_id, data))
        conn.send(create_message("RESPONSE", "CHUNK_OK", {"chunk_id": chunk_id}, CLIENT_ID).encode('utf-8'))

    elif action == "UPLOAD_FINALIZE":
        path = msg.get("data", {}).get("path")
        if CLIENT_ID in upload_buffer:
            chunks = sorted(upload_buffer[CLIENT_ID], key=lambda x: x[0])
            result = write_file_chunked(path, [(cid, data) for cid, data in chunks if data])
            del upload_buffer[CLIENT_ID]
        else:
            result = {"error": "No data"}
        resp = create_message("RESPONSE", "UPLOAD_DONE", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "DELETE_FILE":
        path = msg.get("data", {}).get("path")
        result = delete_file(path)
        resp = create_message("RESPONSE", "DELETE_DONE", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    # ===== NEW COMMANDS: Remote Control & Streaming =====
    elif action == "STREAM_START":
        if remote_controller is None:
            remote_controller = RemoteController(CLIENT_ID, conn.send)
        
        fps = msg.get("data", {}).get("fps", 3)
        quality = msg.get("data", {}).get("quality", 40)
        resolution = tuple(msg.get("data", {}).get("resolution", [800, 600]))
        
        result = remote_controller.start_streaming(fps, quality, resolution)
        resp = create_message("RESPONSE", "STREAM_START", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "STREAM_STOP":
        if remote_controller:
            result = remote_controller.stop_streaming()
        else:
            result = {"status": "error", "message": "Remote controller not initialized"}
        resp = create_message("RESPONSE", "STREAM_STOP", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "MOUSE_MOVE":
        if remote_controller is None:
            remote_controller = RemoteController(CLIENT_ID, conn.send)
        
        x = msg.get("data", {}).get("x", 0)
        y = msg.get("data", {}).get("y", 0)
        result = remote_controller.move_mouse(x, y)
        resp = create_message("RESPONSE", "MOUSE_MOVE", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "MOUSE_CLICK":
        if remote_controller is None:
            remote_controller = RemoteController(CLIENT_ID, conn.send)
        
        button = msg.get("data", {}).get("button", "left")
        clicks = msg.get("data", {}).get("clicks", 1)
        result = remote_controller.click_mouse(button, clicks)
        resp = create_message("RESPONSE", "MOUSE_CLICK", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "KEY_PRESS":
        if remote_controller is None:
            remote_controller = RemoteController(CLIENT_ID, conn.send)
        
        key = msg.get("data", {}).get("key", "")
        result = remote_controller.press_key(key)
        resp = create_message("RESPONSE", "KEY_PRESS", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))

    elif action == "KEY_TYPE":
        if remote_controller is None:
            remote_controller = RemoteController(CLIENT_ID, conn.send)
        
        text = msg.get("data", {}).get("text", "")
        interval = msg.get("data", {}).get("interval", 0.05)
        result = remote_controller.type_text(text, interval)
        resp = create_message("RESPONSE", "KEY_TYPE", result, CLIENT_ID)
        conn.send(resp.encode('utf-8'))


def connect():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect((SERVER_IP, SERVER_PORT))
    print(f"[CLIENT] Kết nối tới {SERVER_IP}:{SERVER_PORT}")

    # Gửi AUTH
    auth = create_message("AUTH", "LOGIN", {"token": TOKEN}, CLIENT_ID)
    client.send(auth.encode('utf-8'))

    # Heartbeat
    threading.Thread(target=send_heartbeat, args=(client,), daemon=True).start()

    # Nhận lệnh
    receive_loop(client)


if __name__ == "__main__":
    connect()