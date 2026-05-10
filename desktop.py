import sys
import threading
import uvicorn
import webview
from database import init_db
from app import app


def start_server():
    init_db()
    uvicorn.run(app, host="127.0.0.1", port=18000, log_level="warning")


def main():
    t = threading.Thread(target=start_server, daemon=True)
    t.start()
    import time
    time.sleep(0.5)
    webview.create_window(
        "我的待办", "http://127.0.0.1:18000",
        width=480, height=720, min_size=(400, 560)
    )
    webview.start()


if __name__ == "__main__":
    main()
