
from Camera.MoveCamera import MoveCamera
from Camera.CameraLocation import CameraLocation
from Arduino.ArduinoSerial import ArduinoSerial

import time
import threading
import os
import re

class CameraManager:

    def __init__(self, stepperSpeed=1):
        self.ser = ArduinoSerial()

        self.location = CameraLocation(mappingValue=10)

        rootDir = os.getcwd()    
        self.mover = MoveCamera(obsbotLibLoc=rootDir + "/c-lib/build/libobsbot-cli.so",
                                libdevLoc=rootDir + "/c-lib/third_party/obsbot-sdk/lib/linux/arm64/libdev.so")

        self.stepperSpeed = stepperSpeed

        receivedThread = threading.Thread(target=self.checkForRecived)
        receivedThread.daemon = True
        receivedThread.start()

    def checkForRecived(self):
            while True:
                if self.ser.recvLikeArduino():
                    if self.ser.dataBuf and self.ser.dataBuf != "Arduino is ready": 
                        coords = self.ser.dataBuf.split(' ')
                        print(f"coordinates: {coords}")

                        self.location.x = self.location.mapLocation(int(coords[0]),self.location.HIGHTOLOW)
                        self.location.y = self.location.mapLocation(int(coords[1]),self.location.HIGHTOLOW)
                        self.location.z = self.location.mapLocation(int(coords[2]),self.location.HIGHTOLOW)

                        self.ser.dataBuf = ""
                time.sleep(0.005)

    def formatStepperLoc(self, x, y, z):
        return ("<" + self.location.mapLocation(x, self.location.LOWTOHIGH) + 
                " " + self.location.mapLocation(y, self.location.LOWTOHIGH) + 
                " " + self.location.mapLocation(z, self.location.LOWTOHIGH) + ">")

    def moveX(self, arg):
        if (arg == "+"):
            self.ser.sendToArduino(self.location.mapLocation(self.location.x + self.stepperSpeed, self.location.LOWTOHIGH),
                                   self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
                                   self.location.mapLocation(self.location.z, self.location.LOWTOHIGH))
            self.location.x = self.location.x + self.stepperSpeed

            # self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
            #                         self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
            #                         self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
            #                         X_COM="j")
            
        elif (arg == "-"):
            self.ser.sendToArduino(self.location.mapLocation(self.location.x - self.stepperSpeed, self.location.LOWTOHIGH),
                                   self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
                                   self.location.mapLocation(self.location.z, self.location.LOWTOHIGH))
            self.location.x = self.location.x - self.stepperSpeed

        # self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
        #                             self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
        #                             self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
        #                             X_COM="i")

        # elif (arg == "s"):
        #     self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
        #                             self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
        #                             self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
        #                             X_COM="s")

        elif (type(arg) != str):
            self.ser.sendToArduino(self.location.mapLocation(arg, self.location.LOWTOHIGH),
                                   self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
                                   self.location.mapLocation(self.location.z, self.location.LOWTOHIGH))
            self.location.x = arg
        else:
            raise Exception("Input should be '+', '-', or an integer")
        

    def moveY(self, arg):
        if (arg == "+"):
            self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.y + self.stepperSpeed, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.z, self.location.LOWTOHIGH))
            self.location.y = self.location.x + self.stepperSpeed

            # self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
            #                         self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
            #                         self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
            #                         Y_COM="j")
        elif (arg == "-"):
            self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.y - self.stepperSpeed, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.z, self.location.LOWTOHIGH))
            self.location.y = self.location.x - self.stepperSpeed

            # self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
            #                             self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
            #                             self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
            #                             Y_COM="i")

            # elif (arg == "s"):
            #     self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
            #                             self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
            #                             self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
            #                             Y_COM="s")
        elif (type(arg) != str):
            self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
                                    self.location.mapLocation(arg, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.z, self.location.LOWTOHIGH))
            self.location.y = arg
        else:
            raise Exception("Input should be '+', '-', or an integer")

    def moveZ(self, arg):
        if (arg == "+"):
            self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.z + self.stepperSpeed, self.location.LOWTOHIGH))
            self.location.z = self.location.x + self.stepperSpeed

            # self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
            #                         self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
            #                         self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
            #                         Z_COM="j")
        elif (arg == "-"):
            self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.z - self.stepperSpeed, self.location.LOWTOHIGH))
            self.location.z = self.location.x - self.stepperSpeed

            # self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
            #                             self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
            #                             self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
            #                             Z_COM="i")

            # elif (arg == "s"):
            #     self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
            #                             self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
            #                             self.location.mapLocation(self.location.z, self.location.LOWTOHIGH),
            #                             Z_COM="s")
        elif (type(arg) != str):
            self.ser.sendToArduino(self.location.mapLocation(self.location.x, self.location.LOWTOHIGH),
                                    self.location.mapLocation(self.location.y, self.location.LOWTOHIGH),
                                    self.location.mapLocation(arg, self.location.LOWTOHIGH))
            self.location.z = arg
        else:
            raise Exception("Input should be '+', '-', or an integer")

    def movePan(self, arg):
        if (arg == "+"):
            self.mover.moveCamera("right")
        elif (arg == "-"):
            self.mover.moveCamera("left")
        elif (arg == "x"):
            self.mover.moveCamera("stop")
        elif (type(arg) != str):
            self.mover.moveCameraTo(arg, self.mover.cameraAngle[1])
        else:
            raise Exception("Input should be '+', '-', or an integer")
        self.location.pan = self.mover.cameraAngle[0]

    def moveTilt(self, arg):
            if (arg == "+"):
                self.mover.moveCamera("up")
            elif (arg == "-"):
                self.mover.moveCamera("down")
            elif (arg == "x"):
                self.mover.moveCamera("stop")
            elif (type(arg) != str):
                self.mover.moveCameraTo(self.mover.cameraAngle[0], arg)
            else:
                raise Exception("Input should be '+', '-', or an integer")
            self.location.tilt = self.mover.cameraAngle[1]

    def moveZoom(self, arg, zoomSpeed=1):
        if (arg == "+"):
            self.mover.setZoom(self.location.zoom+zoomSpeed)
        elif (arg == "-"):
            self.mover.setZoom(self.location.zoom-zoomSpeed)
        elif (type(arg) != str):
            self.mover.setZoom(arg)
        else:
            raise Exception("Input should be '+', '-', or an integer")
        self.location.tilt = self.mover.cameraAngle[1]

    def homeX(self):
        self.ser.sendToArduino()

    def homeY():
        pass

    def homeZ():
        pass

    def homePan():
        pass

    def homeTilt():
        pass

    def homeZoom():
        pass
    
