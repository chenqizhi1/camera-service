from app.rtsp.frame_grabber import get_latest_frame
def is_rtsp_alive() -> bool:
    return get_latest_frame() is not None