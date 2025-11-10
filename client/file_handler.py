# client/file_handler.py
import os
import base64
from common.protocol import create_message

def list_files(path):
    try:
        items = os.listdir(path)
        files = []
        dirs = []
        for item in items:
            full_path = os.path.join(path, item)
            if os.path.isdir(full_path):
                dirs.append(item + "/")
            else:
                size = os.path.getsize(full_path)
                files.append(f"{item} ({size} bytes)")
        return {"dirs": dirs, "files": files}
    except Exception as e:
        return {"error": str(e)}

def read_file_chunked(filepath, chunk_size=1024*50):  # 50KB/chunk
    try:
        with open(filepath, "rb") as f:
            chunk_id = 0
            while True:
                data = f.read(chunk_size)
                if not data:
                    break
                yield chunk_id, base64.b64encode(data).decode()
                chunk_id += 1
        yield -1, ""  # end marker
    except Exception as e:
        yield -1, str(e)

def write_file_chunked(filepath, chunks):
    try:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, "wb") as f:
            for _, b64_data in chunks:
                if not b64_data:
                    break
                f.write(base64.b64decode(b64_data))
        return {"status": "OK"}
    except Exception as e:
        return {"error": str(e)}

def delete_file(filepath):
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
            return {"status": "deleted"}
        else:
            return {"error": "File not found"}
    except Exception as e:
        return {"error": str(e)}