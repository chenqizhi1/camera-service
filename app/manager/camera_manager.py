import os
import cv2
import time
import requests
import datetime
import threading
from getmac import get_mac_address

from app.rtsp import start_rtsp_capture as start_rtsp, get_latest_frame as get_latest
from app.onvif import OnvifCamera, PTZController
from app.logger import logger

class CameraManager:
    def __init__(self):
        self.mac = get_mac_address()
        self.captures_dir = "captures"
        os.makedirs(self.captures_dir, exist_ok=True)

        self._ptz_lock = threading.Lock()

        self.rtsp_url = os.getenv("RTSP_URL")
        # start_rtsp(self.rtsp_url)

        self.ptz = None
        if os.getenv("ONVIF_CAMERA_PTZ_ENABLED") == "true":
            try:
                cam = OnvifCamera(
                    os.getenv("ONVIF_CAMERA_IP"),
                    int(os.getenv("ONVIF_CAMERA_PORT", 80)),
                    os.getenv("ONVIF_CAMERA_USERNAME"),
                    os.getenv("ONVIF_CAMERA_PASSWORD")
                )
                self.ptz = PTZController(cam)
            except Exception as e:
                logger.warning(f"ONVIF camera not available, PTZ disabled: {e}")

    def capture_and_recognize(self, question: str) -> dict:
        frame = get_latest()
        if frame is None:
            raise RuntimeError("No frame available")

        ok, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ok:
            raise RuntimeError("JPEG encode failed")

        img = buffer.tobytes()
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        name = f"img_{ts}.jpg"

        if os.getenv("ONVIF_CAMERA_CAPTURE") == "true":
            with open(f"{self.captures_dir}/{name}", "wb") as f:
                f.write(img)

        files = {"file": (name, img, "image/jpeg")}
        data = {"question": question}
        headers = {
            "Authorization": "Bearer test-token",
            "Device-Id": self.mac,
            "Client-Id": self.mac,
        }

        r = requests.post(
            "https://api.xiaozhi.me/vision/explain",
            headers=headers,
            files=files,
            data=data,
            timeout=15
        )
        r.raise_for_status()
        return r.json()

    def move_ptz(self, direction: str, angle: float):
        if not self.ptz:
            raise RuntimeError("PTZ not enabled")
        # 👇 PTZ 互斥锁，防止并发 PTZ
        with self._ptz_lock:
            logger.info(f"PTZ move start: {direction} {angle}")
            self.ptz.move(direction, angle)
            logger.info("PTZ move end")

        # ⏳ 等待新画面（最多 1.5 秒）
        start = time.time()
        old = get_latest()
        while time.time() - start < 1.5:
            frame = get_latest()
            if frame is not None and frame is not old:
                return

            time.sleep(0.1)