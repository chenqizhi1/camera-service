import time
from app.onvif.onvif_camera import OnvifCamera

class PTZController:
    FULL_ROTATION_SEC = 12.0  # ⚠️ 建议你实测一次

    def __init__(self, onvif_camera: OnvifCamera):
        self.cam = onvif_camera
        self.ptz = onvif_camera.ptz_service()

    def move(self, direction: str, angle: float, speed: float = 0.3):
        if angle <= 0 or angle > 360:
            raise ValueError("angle must be 0~360")

        duration = angle / 360.0 * self.FULL_ROTATION_SEC

        pan, tilt = 0.0, 0.0
        if direction == "left":
            pan = -speed
        elif direction == "right":
            pan = speed
        elif direction == "up":
            tilt = speed
        elif direction == "down":
            tilt = -speed
        else:
            raise ValueError("invalid direction")

        self.ptz.ContinuousMove({
            "ProfileToken": self.cam.token,
            "Velocity": {"PanTilt": {"x": pan, "y": tilt}}
        })

        time.sleep(duration)

        self.ptz.Stop({"ProfileToken": self.cam.token})
