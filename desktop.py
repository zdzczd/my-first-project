import os
import sys
import subprocess
import threading
import time
import uvicorn
from database import init_db
from app import app

PORT = 18000


def start_server():
    init_db()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


def main():
    t = threading.Thread(target=start_server, daemon=True)
    t.start()
    time.sleep(1)

    url = f"http://127.0.0.1:{PORT}"

    # 找 Edge 路径（Win10/11 自带）
    edge_paths = [
        "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
        "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
    ]
    edge = None
    for p in edge_paths:
        if os.path.exists(p):
            edge = p
            break

    if edge:
        subprocess.Popen([edge, f"--app={url}", "--window-size=500,760"])
    else:
        import webbrowser
        webbrowser.open(url)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
