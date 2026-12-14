import ctypes as ct

class MoveCamera:

    def __init__(self, cameraSpeed=90, cameraAngle=(0,0), obsbotLibLoc="", libdevLoc=""):
        # range of 0 - 90
        self.cameraSpeed = cameraSpeed
        # range of 
        # 0 -129 - 129
        # 1  -59 - 59
        self.cameraAngle = cameraAngle
        self.cameraFocus = 0

        self.libdevLoc = libdevLoc
        self.obsbotLibLoc = obsbotLibLoc
        
        self.autoFocus = True

        # Link both c++ libraries using the ctypes python library
        try:
            self.libdev = ct.CDLL(self.libdevLoc, mode=ct.RTLD_GLOBAL)
            self.obsbotLib = ct.CDLL(self.obsbotLibLoc)
        except OSError:
            raise Exception("The libdev library only works on linux")

        # These report back: 0 = the camera took it, -100 = no camera,
        # -101 = not on this model, anything else = the SDK's error (e.g. busy)
        for name in ("devicesWrapper", "deviceGeneration", "gimbalAngleWrapper", "zoomWrapper"):
            getattr(self.obsbotLib, name).restype = ct.c_int

        # The camera may be missing now, or drop off USB and come back later:
        # the library follows it, and ensureSetup() re-applies the settings to
        # each new connection. devicesWrapper() scans for 5 s.
        self.generation = 0
        if self.obsbotLib.devicesWrapper():
            self.ensureSetup()
        else:
            print("MoveCamera: no OBSBOT camera yet - it is taken up when plugged in", flush=True)

    # which camera connection is current: 0 = none, else changes on each reconnect
    def connection(self):
        return self.obsbotLib.deviceGeneration()

    # apply the camera settings once per connection; returns connection()
    def ensureSetup(self):
        gen = self.connection()
        if gen and gen != self.generation:
            self.obsbotLib.hdrWrapper(ct.c_int(1))
            self.obsbotLib.whiteBalanceWrapper(ct.c_int(0), ct.c_int(0))
            self.obsbotLib.exposureWrapper(ct.c_int(0), ct.c_bool(True))
            self.generation = gen
        return gen

    # move camrea angle to the given angle; returns 0 when the camera took it
    def moveCameraTo(self, location:tuple):
        self.cameraAngle = tuple(location)
        self.cameraAngleCheck()   # keep it in range before it is sent, not after
        return self.obsbotLib.gimbalAngleWrapper(ct.c_double(self.cameraAngle[1]), ct.c_double(self.cameraAngle[0]))
    
    # move camera in a given direction
    def moveCamera(self, direction:str, panRate=1): 
        match direction:
            case "up":
                self.moveCameraTo((self.cameraAngle[0],self.cameraAngle[1]-panRate)) # 0 -1 is up
            case "down":
                self.moveCameraTo((self.cameraAngle[0],self.cameraAngle[1]+panRate)) # 0 1 is down
            case "left":
                self.moveCameraTo((self.cameraAngle[0]+panRate,self.cameraAngle[1])) # 1 0 is left
            case "right":
                self.moveCameraTo((self.cameraAngle[0]-panRate,self.cameraAngle[1])) # -1 0 is right
            case "center":
                self.moveCameraTo((0,0)) # 0 0 is default position
                self.setZoom(0)
            case _:
                raise Exception("Please use a valid direction!")

    # a check to run to make sure the angle of the camera gimble does not go out of range
    def cameraAngleCheck(self):
        if self.cameraAngle[0] < -129:
            self.cameraAngle = (-129,self.cameraAngle[1])
        if self.cameraAngle[0] > 129:
            self.cameraAngle = (129,self.cameraAngle[1])
        if self.cameraAngle[1] < -59:
            self.cameraAngle = (self.cameraAngle[0],-59)
        if self.cameraAngle[1] > 59:
            self.cameraAngle = (self.cameraAngle[0],59)
    
    # move camera in a given direction at a constant speed
    def smotheCameraMove(self, direction, speed=10):
        match direction:
            case "up":
                self.obsbotLib.gimbalSpeedWrapper(ct.c_double(speed), ct.c_double(0))
            case "down":
                self.obsbotLib.gimbalSpeedWrapper(ct.c_double(-1 * speed), ct.c_double(0))
            case "left":
                self.obsbotLib.gimbalSpeedWrapper(ct.c_double(0), ct.c_double(speed))
            case "right":
                self.obsbotLib.gimbalSpeedWrapper(ct.c_double(0), ct.c_double(-1 * speed))
            case "stop":
                self.obsbotLib.gimbalSpeedWrapper(ct.c_double(0), ct.c_double(0))
            case _:
                raise Exception("Please use a valid direction!")
    
    # puts the camera to sleep
    def sleep(self):
        self.obsbotLib.deviceStatusWrapper(ct.c_char_p(b"sleep"))

    # sets the zoom of the camera
    def setZoom(self, zoomLevel):
        return self.obsbotLib.zoomWrapper(ct.c_double(1 + (zoomLevel/100)))

    # sets the focus of the camrea if autofocus is turned off
    def setFocus(self, focusLevel):
        self.cameraFocus = focusLevel
        self.obsbotLib.focusWrapper(self.cameraFocus, self.autoFocus)

    # toggles camrea autofocus
    def changeAutofocus(self):
        self.autoFocus = not self.autoFocus
        self.obsbotLib.focusWrapper(self.cameraFocus, self.autoFocus)
            
if __name__ == "__main__":
    raise Exception("Dont run this file")
    # import tkinter as tk
    # from Keypad import Keypad

    # cameraMover = MoveCamera()
    # cameraMover.moveCamera("center")

    # root = tk.Tk()

    # mainFrame = tk.Frame(root)

    # # DPad managment
    # DPad = Keypad(mainFrame, rows=3, columns=3, height = 10, width = 25,
    #                    activebackground="#767676")

    # DPad.buttonList[0][1].config(text=" Up  ")
    # DPad.buttonList[0][1].bind('<ButtonPress-1>', lambda x: cameraMover.smotheCameraMove("up"))
    # DPad.buttonList[0][1].bind('<ButtonRelease-1>', lambda x: cameraMover.smotheCameraMove("stop"))

    # DPad.buttonList[1][0].config(text="Left ")
    # DPad.buttonList[1][0].bind('<ButtonPress-1>', lambda x: cameraMover.smotheCameraMove("left"))
    # DPad.buttonList[1][0].bind('<ButtonRelease-1>', lambda x: cameraMover.smotheCameraMove("stop"))

    # DPad.buttonList[1][1].config(text="Reset", command = lambda: cameraMover.continuousCameraMove("center"))

    # DPad.buttonList[1][2].config(text="Right")
    # DPad.buttonList[1][2].bind('<ButtonPress-1>', lambda x: cameraMover.smotheCameraMove("right"))
    # DPad.buttonList[1][2].bind('<ButtonRelease-1>', lambda x: cameraMover.smotheCameraMove("stop"))

    # DPad.buttonList[2][1].config(text="Down ")
    # DPad.buttonList[2][1].bind('<ButtonPress-1>', lambda x: cameraMover.smotheCameraMove("down"))
    # DPad.buttonList[2][1].bind('<ButtonRelease-1>', lambda x: cameraMover.smotheCameraMove("stop"))

    # # widget Packing
    # mainFrame.pack(side="top")

    # # root config
    # root.title("Camera Control Text")

    # root.mainloop()
