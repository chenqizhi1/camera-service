# app/main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
import cv2
import os

from app.logger import logger
from app.rtsp.frame_grabber import start_rtsp_capture as start, get_latest_frame as get_latest, sanitize_rtsp_url
from app.rtsp.rtsp_check import is_rtsp_alive
from app.manager.camera_manager import CameraManager


CAMERA_USER = os.getenv("CAMERA_USER", "admin")
CAMERA_PASSWORD = os.getenv("CAMERA_PASSWORD", "11111")
CAMERA_IP = os.getenv("CAMERA_IP", "192.168.1.1")
CAMERA_PORT = os.getenv("CAMERA_PORT", "554")
CAMERA_CHANNEL = os.getenv("CAMERA_CHANNEL", "1")
CAMERA_STREAM_TYPE = os.getenv("CAMERA_STREAM_TYPE", "rtsp")
CAMERA_STREAM_QUALITY = os.getenv("CAMERA_STREAM_QUALITY", "1")


RTSP_URL = f"{CAMERA_STREAM_TYPE}://{CAMERA_USER}:{CAMERA_PASSWORD}@{CAMERA_IP}:{CAMERA_PORT}/{CAMERA_CHANNEL}/{CAMERA_STREAM_QUALITY}"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ===== startup =====
    if not RTSP_URL:
        logger.error("RTSP_URL is not set")
        raise RuntimeError("RTSP_URL is not set")

    logger.info(f"Camera service starting...")
    rtsp_url = sanitize_rtsp_url(RTSP_URL)
    start(rtsp_url)

    # ✅ 在lifespan中初始化CameraManager，确保RTSP已经启动
    global camera_mgr
    camera_mgr = CameraManager()
    
    yield  # 👈 应用运行期间卡在这里

    # ===== shutdown =====
    logger.info("Camera service shutting down")
    # 这里将来可以安全释放资源

app = FastAPI(
    title="Camera Service",
    version="2.0.0",
    lifespan=lifespan
)

@app.get("/health")
def health():
    return {"status": "ok"}

# MCP / Web：检查 RTSP 状态
@app.get("/camera/check")
def camera_check(rtsp: str):
    if not is_rtsp_alive():
        raise HTTPException(503, "RTSP not ready")
    return {"status": "connected"}

@app.get("/camera/frame")
def camera_frame():
    frame = get_latest()
    if frame is None:
        raise HTTPException(404, "No frame yet")

    ok, jpg = cv2.imencode(".jpg", frame)
    if not ok:
        raise HTTPException(500, "Encode failed")

    return Response(jpg.tobytes(), media_type="image/jpeg")

# MCP / Web：获取最新一帧
@app.get("/camera/frame/latest.jpg")
def camera_frame_latest_jpg():
    frame = get_latest()
    if frame is None:
        raise HTTPException(404, "No frame yet")

    ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise HTTPException(500, "Encode failed")

    return Response(
        jpg.tobytes(),
        media_type="image/jpeg",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        }
    )

# MCP：视觉识别（最终形态）
@app.post("/camera/recognize")
def recognize(question: str = Query(...)):
    """
    MCP 视觉识别唯一入口
    """
    try:
        return camera_mgr.capture_and_recognize(question)
    except Exception as e:
        logger.exception("recognize failed")
        return {"success": False, "error": str(e)}
    
# MCP：云台控制
@app.post("/camera/ptz")
def camera_ptz(direction: str, angle: float):
    try:
        camera_mgr.move_ptz(direction, angle)
        return {"status": "moving"}
    except Exception as e:
        raise HTTPException(400, str(e))