# server/server_controller.py
"""
Controller layer - Xử lý logic nghiệp vụ cho server
Tách biệt khỏi UI để dễ maintain và test
"""

import os
import base64
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from common.protocol import create_message
from server_main import clients, broadcast_command


class ServerController:
    """Controller xử lý tất cả logic nghiệp vụ"""
    
    def __init__(self):
        self.selected_client = None
        self.streaming_active = False
        self.keylog_buffer = {}
        self.keylog_running = set()
        self.last_click_pos = (0, 0)
        
    # ==================== CLIENT MANAGEMENT ====================
    
    def get_connected_clients(self):
        """Lấy danh sách clients đang kết nối"""
        return list(clients.keys())
    
    def select_client(self, client_id):
        """Chọn client để điều khiển"""
        if client_id in clients:
            self.selected_client = client_id
            return True, f"Selected client: {client_id}"
        return False, f"Client {client_id} not found"
    
    def get_selected_client(self):
        """Lấy client đang được chọn"""
        return self.selected_client
    
    def is_client_connected(self, client_id=None):
        """Kiểm tra client có đang kết nối không"""
        target = client_id or self.selected_client
        return target and target in clients
    
    # ==================== BASIC COMMANDS ====================
    
    def get_system_info(self, client_id=None):
        """Yêu cầu thông tin hệ thống từ client"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("SYSINFO", target_id=target)
        return True, f"System info requested from {target}"
    
    def take_screenshot(self, client_id=None):
        """Chụp màn hình client"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("SCREENSHOT", target_id=target)
        return True, f"Screenshot requested from {target}"
    
    # ==================== KEYLOGGER ====================
    
    def start_keylogger(self, client_id=None):
        """Bắt đầu keylogger"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("KEYLOG_START", target_id=target)
        self.keylog_running.add(target)
        self.keylog_buffer[target] = ""
        
        return True, f"Keylogger started on {target}"
    
    def stop_keylogger(self, client_id=None):
        """Dừng keylogger"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("KEYLOG_STOP", target_id=target)
        
        if target in self.keylog_running:
            self.keylog_running.remove(target)
            full_log = self.keylog_buffer.get(target, "")
            if target in self.keylog_buffer:
                del self.keylog_buffer[target]
            return True, f"Keylogger stopped. Log: {full_log}"
        
        return True, f"Keylogger stopped on {target}"
    
    def append_keylog(self, client_id, text):
        """Thêm keylog vào buffer"""
        if client_id in self.keylog_running:
            self.keylog_buffer[client_id] += text
    
    def get_keylog_buffer(self):
        """Lấy toàn bộ keylog buffer"""
        return self.keylog_buffer
    
    def get_keylog_running_clients(self):
        """Lấy danh sách clients đang chạy keylogger"""
        return self.keylog_running
    
    # ==================== STREAMING ====================
    
    def start_streaming(self, fps=3, quality=40, resolution=(800, 600), client_id=None):
        """Bắt đầu streaming"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("STREAM_START", {
            "fps": fps,
            "quality": quality,
            "resolution": list(resolution)
        }, target_id=target)
        
        self.streaming_active = True
        return True, f"Streaming started on {target} (FPS: {fps}, Quality: {quality})"
    
    def stop_streaming(self, client_id=None):
        """Dừng streaming"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("STREAM_STOP", target_id=target)
        self.streaming_active = False
        
        return True, f"Streaming stopped on {target}"
    
    def is_streaming_active(self):
        """Kiểm tra streaming có đang active không"""
        return self.streaming_active
    
    # ==================== REMOTE CONTROL ====================
    
    def remote_click(self, x, y, button='left', client_id=None):
        """
        Điều khiển click chuột từ xa
        Gửi 2 commands: MOUSE_MOVE + MOUSE_CLICK
        """
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        # Lưu vị trí click
        self.last_click_pos = (x, y)
        
        # BƯỚC 1: Di chuyển chuột
        broadcast_command("MOUSE_MOVE", {"x": x, "y": y}, target_id=target)
        
        # BƯỚC 2: Click
        clicks = 2 if button == 'double' else 1
        broadcast_command("MOUSE_CLICK", {
            "button": button,
            "clicks": clicks
        }, target_id=target)
        
        return True, f"{button} click at ({x}, {y})"
    
    def remote_move_mouse(self, x, y, client_id=None):
        """Di chuyển chuột (không click)"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("MOUSE_MOVE", {"x": x, "y": y}, target_id=target)
        return True, f"Mouse moved to ({x}, {y})"
    
    def remote_type_text(self, text, interval=0.02, client_id=None):
        """Gõ text từ xa"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        if not text:
            return False, "No text to send"
        
        broadcast_command("KEY_TYPE", {
            "text": text,
            "interval": interval
        }, target_id=target)
        
        display_text = text[:50] + "..." if len(text) > 50 else text
        return True, f"Typed: {display_text}"
    
    def remote_press_key(self, key, client_id=None):
        """Nhấn phím từ xa"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("KEY_PRESS", {"key": key}, target_id=target)
        return True, f"Key pressed: {key}"
    
    def quick_click(self, client_id=None):
        """Click lại tại vị trí cuối cùng"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        x, y = self.last_click_pos
        broadcast_command("MOUSE_CLICK", {
            "button": "left",
            "clicks": 1
        }, target_id=target)
        
        return True, f"Quick click at ({x}, {y})"
    
    # ==================== FILE OPERATIONS ====================
    
    def list_files(self, path=".", client_id=None):
        """Liệt kê files trên client"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        broadcast_command("LIST_FILES", {"path": path}, target_id=target)
        return True, f"List files at '{path}'"
    
    def download_file(self, filepath, client_id=None):
        """Download file từ client"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        if not filepath:
            return False, "No file path specified"
        
        broadcast_command("DOWNLOAD_FILE", {"path": filepath}, target_id=target)
        return True, f"Downloading '{filepath}'"
    
    def upload_file(self, local_filepath, remote_path, client_id=None):
        """Upload file lên client"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        if target not in clients:
            return False, "Client connection lost"
        
        conn = clients[target][0]
        chunk_size = 1024 * 50  # 50KB chunks
        
        try:
            with open(local_filepath, "rb") as f:
                chunk_id = 0
                while True:
                    data = f.read(chunk_size)
                    if not data:
                        break
                    
                    b64 = base64.b64encode(data).decode()
                    msg = create_message("COMMAND", "UPLOAD_CHUNK", {
                        "path": remote_path,
                        "chunk_id": chunk_id,
                        "data": b64
                    }, target)
                    conn.send(msg.encode('utf-8'))
                    chunk_id += 1
                
                # Finalize upload
                finalize_msg = create_message("COMMAND", "UPLOAD_FINALIZE", 
                                             {"path": remote_path}, target)
                conn.send(finalize_msg.encode('utf-8'))
            
            return True, f"Uploaded '{local_filepath}' to '{remote_path}'"
        
        except Exception as e:
            return False, f"Upload failed: {str(e)}"
    
    def delete_file(self, filepath, client_id=None):
        """Xóa file trên client"""
        target = client_id or self.selected_client
        if not self.is_client_connected(target):
            return False, "Client not connected"
        
        if not filepath:
            return False, "No file path specified"
        
        broadcast_command("DELETE_FILE", {"path": filepath}, target_id=target)
        return True, f"Delete file '{filepath}'"
    
    # ==================== UTILITY ====================
    
    def get_last_click_position(self):
        """Lấy vị trí click cuối cùng"""
        return self.last_click_pos
    
    def reset_state(self):
        """Reset toàn bộ state"""
        self.selected_client = None
        self.streaming_active = False
        self.keylog_buffer.clear()
        self.keylog_running.clear()
        self.last_click_pos = (0, 0)