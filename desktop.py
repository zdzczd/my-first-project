import os
import sys
import subprocess
import threading
import time
from io import StringIO
import uvicorn
from database import init_db
from app import app

PORT = 18000


def start_server():
    # 修复 PyInstaller windowed 模式下 sys.stdout 为 None 的问题
    if sys.stdout is None:
        sys.stdout = StringIO()
    if sys.stderr is None:
        sys.stderr = StringIO()
    init_db()
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="critical", access_log=False)
    config.log_config = None
    server = uvicorn.Server(config)
    server.run()


def main():
    t = threading.Thread(target=start_server, daemon=True)
    t.start()

    import urllib.request
    started = False
    for _ in range(6):
        time.sleep(0.3)
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/tasks")
            started = True
            break
        except Exception:
            pass

    if not started:
        import tkinter.messagebox as mb
        mb.showerror("启动失败", "无法启动服务器。\n请检查是否有其他程序占用端口 18000。")
        return

    url = f"http://127.0.0.1:{PORT}"

    edge_paths = [
        "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
        "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
    ]
    edge = next((p for p in edge_paths if os.path.exists(p)), None)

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
