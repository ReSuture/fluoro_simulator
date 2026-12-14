
import os
import serial
import time
import sys
import glob
import re

class ArduinoSerial:

    def waitForArduino(self):
        # wait until the Arduino sends 'Arduino is ready' - allows time for Arduino reset
        # it also ensures that any bytes left over from a previous message are discarded
        print("Waiting for Arduino to reset")

        if self.recvLikeArduino():
            if self.dataBuf.find("Arduino is ready") != -1:
                print("Connected to Arduino")
                self.dataBuf = ""
        

    def recvLikeArduino(self):
        if self.serialPort.inWaiting() > 0:
            self.dataBuf = self.serialPort.readline().decode("utf-8").rstrip()
            if (self.dataBuf.find('<') == 0 and self.dataBuf.find('>') > 0):
                self.dataBuf = re.sub(r'[<>]', '', self.dataBuf)
                return True
            else:
                print(f"failed message: {self.dataBuf}")
                return False

        
    def sendToArduino(self, x, y, z, X_COM="s", Y_COM="s", Z_COM="s"):
        # message will always be <x y z X_COM Y_COM Z_COM>
        # the first three are direct coordinates for the stepeprs to move to
        # the last three are directions to give to the steppers
        # h - homes the stepper
        # i - jogs the stepper in the - direction
        # j - jogs the stepper in the + direction

        stringWithMarkers = f"<{x} {y} {z} {X_COM} {Y_COM} {Z_COM}>"

        self.serialPort.write(stringWithMarkers.encode("utf-8")) # encode needed for Python3

    def connect(self, baud_rate=115200):
        # Serial initialization
        ser=None
        print('connecting...')
        # ARDUINO_PORT (or fluoro_web.py --arduino PORT) names the port to use
        # instead of the list below - e.g. /tmp/fake-arduino, the stand-in
        # Arduino from fake_arduino.py. Any pyserial URL works.
        override = os.environ.get("ARDUINO_PORT")
        if override:
            try:
                ser = serial.serial_for_url(override, baudrate=baud_rate, timeout=0.1)
                self.serialPortName = override
                print('connected to ' + override)
            except Exception as e:
                print('failed to connect to ' + override + ': ' + str(e))
            time.sleep(2)
            return ser
        if sys.platform.startswith('win'):
            portList = ['COM0','COM1','COM2','COM3','COM4','COM5','COM6', 'COM7'] # windows ports
            for p in portList:
                try:
                    ser = serial.Serial(p, baudrate=baud_rate,  timeout=0.1)
                    self.serialPortName = p
                    print('connected to ' + p)
                    break
                except:
                    print('failed to connect to ' + p + ' atempting other ports')
        elif sys.platform.startswith('linux') or sys.platform.startswith('cygwin'):
            linuxPorts = ['/dev/ttyAMA10', "/dev/ttyAMA0"] # linux ports
            for p in linuxPorts:
                try:
                    ser = serial.Serial(p, baudrate=baud_rate,  timeout=0.1)
                    self.serialPortName = p
                    print('connected to ' + p)
                    break
                except:
                    print('failed to connect to ' + p + ' atempting other ports')
        # Delay for serial setup
        time.sleep(2)
        return ser

    def __init__(self, baudRate=115200):

        # Each message sent and recived is placed inside arrow brackets to confirm
        # if the message is sent completly
        self.startMarker = '<'
        self.endMarker = '>'
        self.dataBuf = ""

        self.baudRate = baudRate
        
        self.serialPort = self.connect(baudRate)
        if self.serialPort is None:
            raise RuntimeError("No Arduino serial port could be opened")
        self.waitForArduino()


def list_ports():
    """ Lists serial port names

        :raises EnvironmentError:
            On unsupported or unknown platforms
        :returns:
            A list of the serial ports available on the system
    """
    if sys.platform.startswith('win'):
        ports = ['COM%s' % (i + 1) for i in range(256)]
    elif sys.platform.startswith('linux') or sys.platform.startswith('cygwin'):
        # this excludes your current terminal "/dev/tty"
        ports = glob.glob('/dev/tty[A-Za-z]*')
    elif sys.platform.startswith('darwin'):
        ports = glob.glob('/dev/tty.*')
    else:
        raise EnvironmentError('Unsupported platform')

    result = []
    for port in ports:
        try:
            s = serial.Serial(port)
            s.close()
            result.append(port)
        except (OSError, serial.SerialException):
            pass
    return result

if __name__ == "__main__":
    print(f"Ports: {list_ports()}")
    
    # ps = ArduinoSerial(115200)
    # coordinates = {
    #     "x": 0,
    #     "y": 0,
    #     "z": 0
    # }
    # prevTime = time.time()
    # while True:     
    #     arduinoReply = ps.recvLikeArduino() # check for a reply
    #     if not (arduinoReply == 'XXX'):
    #         print(arduinoReply)
            
    #         # send a message at intervals
    #     if time.time() - prevTime > 1.0:
    #         ps.sendToArduino(f"{coordinates['x']} {coordinates['y']} {coordinates['z']}")
    #         prevTime = time.time()