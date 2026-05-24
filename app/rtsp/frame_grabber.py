# app/rtsp/frame_grabber.py
import cv2
import threading
import time
from app.logger import logger
from urllib.parse import urlparse, quote

_latest_frame = None
_lock = threading.Lock()
_running = False

TARGET_FPS = 3
FRAME_INTERVAL = 1 / TARGET_FPS


def sanitize_rtsp_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.password:
        safe_pw = quote(parsed.password, safe="")
        return url.replace(parsed.password, safe_pw)
    return url


def start_rtsp_capture(rtsp_url: str):
    global _running
    if _running:
        return

    _running = True

    def _loop():
        global _latest_frame

        logger.info("RTSP capture thread started")

        cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        last_ts = 0

        while True:
            now = time.time()
            if now - last_ts < FRAME_INTERVAL:
                time.sleep(0.01)
                continue

            # 🔥 核心：主动清空缓冲区，只取最后一帧
            frame = None
            grabbed = False
            for _ in range(6):  # 5~10 都可以
                ok, f = cap.read()
                if not ok:
                    break
                frame = f
                grabbed = True

            if not grabbed or frame is None:
                logger.warning("RTSP read failed, reconnecting...")
                cap.release()
                time.sleep(1)
                cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                continue

            with _lock:
                _latest_frame = frame

            last_ts = now

    threading.Thread(target=_loop, daemon=True).start()


def get_latest_frame():
    with _lock:
        return None if _latest_frame is None else _latest_frame.copy()
