import os
import sys
import subprocess
import threading
import time
import logging
import uvicorn
from database import init_db
from app import app

PORT = 18000


def start_server():
    init_db()
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning", access_log=False)
    config.log_config = None
    server = uvicorn.Server(config)
    server.run()


def main():
    t = threading.Thread(target=start_server, daemon=True)
    t.start()

    # 等待服务器就绪
    import urllib.request
    for i in range(20):
        time.sleep(0.5)
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/tasks")
            break
        except Exception:
            pass

    url = f"http://127.0.0.1:{PORT}"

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
