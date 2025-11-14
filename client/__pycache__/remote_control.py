# client/remote_control.py
import pyautogui
import threading
import time
from mss import mss
from PIL import Image
import io
import base64

# Disable pyautogui fail-safe
pyautogui.FAILSAFE = False

class RemoteController:
    """Handle remote control operations on client side"""
    
    def __init__(self, client_id, send_func):
        self.client_id = client_id
        self.send_func = send_func
        self.streaming = False
        self.stream_thread = None
        self.screen_size = pyautogui.size()
        
    def start_streaming(self, fps=3, quality=40, resolution=(800, 600)):
        """Start screen streaming"""
        if self.streaming:
            return {"status": "error", "message": "Already streaming"}
        
        self.streaming = True
        self.stream_thread = threading.Thread(
            target=self._stream_loop,
            args=(fps, quality, resolution),
            daemon=True
        )
        self.stream_thread.start()
        
        print(f"[STREAMING] Started at {fps} FPS, quality {quality}, resolution {resolution}")
        return {"status": "success", "message": "Streaming started"}
    
    def stop_streaming(self):
        """Stop screen streaming"""
        if not self.streaming:
            return {"status": "error", "message": "Not streaming"}
        
        self.streaming = False
        if self.stream_thread:
            self.stream_thread.join(timeout=2)
        
        print("[STREAMING] Stopped")
        return {"status": "success", "message": "Streaming stopped"}
    
    def _stream_loop(self, fps, quality, resolution):
        """Internal streaming loop"""
        from common.protocol import create_message
        
        with mss() as sct:
            monitor = sct.monitors[1]  # Primary monitor
            
            while self.streaming:
                try:
                    # Capture screen
                    img = sct.grab(monitor)
                    pil_img = Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")
                    
                    # Resize to target resolution
                    pil_img = pil_img.resize(resolution, Image.Resampling.LANCZOS)
                    
                    # Convert to JPEG with compression
                    buf = io.BytesIO()
                    pil_img.save(buf, format="JPEG", quality=quality)
                    
                    # Encode to base64
                    frame_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')
                    
                    # Send frame
                    msg = create_message(
                        "DATA",
                        "STREAM_FRAME",
                        {
                            "frame": frame_b64,
                            "resolution": resolution,
                            "screen_size": list(self.screen_size)
                        },
                        self.client_id
                    )
                    
                    self.send_func(msg.encode('utf-8'))
                    
                    # Control FPS
                    time.sleep(1.0 / fps)
                    
                except Exception as e:
                    print(f"[STREAMING ERROR] {e}")
                    break
    
    def move_mouse(self, x, y):
        """Move mouse to absolute position"""
        try:
            pyautogui.moveTo(x, y, duration=0.1)
            return {"status": "success", "message": f"Mouse moved to ({x}, {y})"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def click_mouse(self, button='left', clicks=1):
        """Click mouse button"""
        try:
            if button == 'left':
                pyautogui.click(clicks=clicks)
            elif button == 'right':
                pyautogui.rightClick()
            elif button == 'middle':
                pyautogui.middleClick()
            elif button == 'double':
                pyautogui.doubleClick()
            
            return {"status": "success", "message": f"{button} click performed"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def press_key(self, key):
        """Press a single key"""
        try:
            pyautogui.press(key)
            return {"status": "success", "message": f"Key '{key}' pressed"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def type_text(self, text, interval=0.05):
        """Type text string"""
        try:
            pyautogui.write(text, interval=interval)
            return {"status": "success", "message": f"Typed: {text}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def get_screen_size(self):
        """Get screen dimensions"""
        return {
            "status": "success",
            "screen_size": list(self.screen_size)
        }