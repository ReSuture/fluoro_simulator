
class CameraLocation:

    def __init__(self, mappingValue=10, focus=0, zoom=0, pan=0, tilt=0):
        self.mappingValue = mappingValue
        self.HIGHTOLOW = True
        self.LOWTOHIGH = False

        self.focus = 0
        self.zoom = 0
        self.pan = 0
        self.tilt = 0

        self.x = 0
        self.y = 0
        self.z = 0

        self.focus = focus
        self.zoom = zoom
        self.pan = pan
        self.tilt = tilt

    def resetFocus(self):
        self.focus = 0

    def resetZoom(self):
        self.zoom = 0

    def resetPan(self):
        self.pan = 0
    
    def resetTilt(self):
        self.tilt = 0

    def resetX(self):
        self.x = 0

    def resetY(self):
        self.y = 0

    def resetZ(self):
        self.z = 0

    def resetAll(self):
        self.focus = 0
        self.zoom = 0
        self.pan = 0
        self.tilt = 0

        self.x = 0
        self.y = 0
        self.z = 0

    def mapLocation(self, location, mapping):
        if mapping:
            return int(location * (1/self.mappingValue))
        else:
            return int(location * self.mappingValue)
