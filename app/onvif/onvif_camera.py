from onvif import ONVIFCamera

class OnvifCamera:
    def __init__(self, ip, port, user, password):
        self.camera = ONVIFCamera(ip, port, user, password)
        media = self.camera.create_media_service()
        profiles = media.GetProfiles()
        if not profiles:
            raise RuntimeError("ONVIF profiles not found")

        self.profile = profiles[0]
        self.token = self.profile.token

    def ptz_service(self):
        return self.camera.create_ptz_service()
