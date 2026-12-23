import serial

VOLTAGE_COEFF = 5.0
AMPS0_COEFF = 10.0
AMPS1_COEFF = 10.0

class Ampmeter:
    def __init__(self, serialport):
        self.ser = serial.Serial(serialport, baudrate=57600, timeout=0)
        # timeout=1.5 waits up to 1.5 seconds for data.  A value of None means block forever, and 0 means non-blocking (return immediately)
        self.voltage = 0.0
        self.amps0 = 0.0
        self.tare0 = 0.0
        self.amps1 = 0.0
        self.tare1 = 0.0
        self.lastRead = b''

    def readRaw(self):
        self.lastRead = self.ser.readline().decode("utf-8")
        if self.lastRead:
            numbers = self.lastRead.rstrip().split(',') # should be three strings which are numbers
            if len(numbers) == 3:
                self.voltage = int(numbers[0]) / VOLTAGE_COEFF
                self.amps0 = int(numbers[1]) / AMPS0_COEFF
                self.amps1 = int(numbers[2]) / AMPS1_COEFF

        return self.lastRead # this will be fale if no read
        # if not data:  # b'' → timeout, nothing arrived

    def tareAmps0(self):
        self.tare0 = self.amps0
        self.amps0 = 0.0

    def tareAmps1(self):
        self.tare1 = self.amps1
        self.amps1 = 0.0

    def read(self):
        return self.ser.readline().decode("utf-8")
