from pylibftdi import Device
import time
import math

#define REG_DEV_STATUS      1
REG_GPAI = 1
#define REG_VCELL1          3
#define REG_VCELL2          5
#define REG_VCELL3          7
#define REG_VCELL4          9
#define REG_VCELL5          0xB
#define REG_VCELL6          0xD
#define REG_TEMPERATURE1    0xF
#define REG_TEMPERATURE2    0x11
#define REG_ALERT_STATUS    0x20
#define REG_FAULT_STATUS    0x21
#define REG_COV_FAULT       0x22
#define REG_CUV_FAULT       0x23
REG_ADC_CTRL  =       0x30
REG_IO_CTRL   =       0x31
REG_BAL_CTRL  =       0x32
REG_BAL_TIME  =       0x33
REG_ADC_CONV  =       0x34
REG_ADDR_CTRL =       0x3B

#define MAX_MODULE_ADDR     0x3E
#define EEPROM_VERSION      0x10    //update any time EEPROM struct below is changed.
#define EEPROM_PAGE         0

REG_ALERT_STATUS = 0x20

def hex(arr):
    return(''.join(' {:02x}'.format(x) for x in arr))

def tempCalc(b1,b2):
    # tempTemp = (1.78f / (     (buff[17] * 256 + buff[18] + 2)   / 33046.0f) - 3.57f);
    t = 1000 * (1.78*float(33046) / (int(b1) * 256 + int(b2) + 2)  - 3.57)
    if t <= 0:
        error("Bad temperature reading: b1={}, b2={}, val = {}".format(b1,b2,t))
    # tempCalc =  1.0f / (0.0007610373573f + (0.0002728524832 * logf(tempTemp)) + (powf(logf(tempTemp), 3) * 0.0000001022822735f));            
    t = 1 / (0.0007610373573 + 0.0002728524832 * math.log(t) + 0.0000001022822735 * (math.log(t)**3))
    return(t - 273.15)          

def genCRC(data):
    generator = 7
    crc = 0
    for b in data:
        crc = crc ^ b 
        for i in range(8):
            if (crc & 0x80) != 0:
                crc = ((crc << 1) ^ generator) & 255
            else:
                crc <<= 1
    # Note: genCRC([x1, x2, ... xn]) == 0 iff genCRC([x1,x2,...xn-1]) == xn
    return(crc) 

class BMSBoard:
    def __init__(self, bus, address,logger):
        self.logger = logger
        self.bus = bus
        self.address = address
        self.log("debug","Created BMSBoard {}.".format(address))

    def log(self,cat,s):
        self.logger.log(cat,s)

    def __str__(self):
        s = "BMS Board {:2d} ".format(self.address)
        s += "Alerts: {}, Faults: {} ".format(self.alerts, self.faults)
        s += " (Over Voltage: {}, Under: {})".format(self.cov_faults, self.cuv_faults)
        s += ", Voltages = "+"".join("{0:.4f}V ".format(v) for v in self.cellVolt)
        moduleVolt_error = self.moduleVolt - sum(self.cellVolt)
        if abs(moduleVolt_error) > 0.5:
            s += ", Alert! voltage total off by {0:.2f}V".format()
        s += ", Temps = {0:.2f}C {1:.2f}C".format(self.temperatures[0],self.temperatures[1])
        return s

    def csv_list(self):
        list = [self.address, self.alerts, self.faults, self.cov_faults, self.cuv_faults, self.moduleVolt]
        return(list+self.cellVolt+self.temperatures)

    def update(self):
        self.readStatus()
        self.readModuleValues()
        self.log("info", "Board {} status: {}".format(self.address,self))

    def send_and_receive_reply(self, command, param, isWrite = False):
        return(self.bus.send_and_receive_reply_to(self.address,command, param, isWrite))

    def readStatus(self):
        r = self.send_and_receive_reply(REG_ALERT_STATUS,4)
        self.alerts,self.faults,self.cov_faults, self.cuv_faults = r[3:7]

    def readModuleValues(self):
        # ADC Auto mode, read every ADC input we can (Both Temps, Pack, 6 cells)
        self.send_and_receive_reply(REG_ADC_CTRL, 0b00111101, True)
        # enable temperature measurement VSS pins
        self.send_and_receive_reply(REG_IO_CTRL, 0b00000011, True)
        # start all ADC conversions        
        self.send_and_receive_reply(REG_ADC_CONV, 1, True)
        r = self.send_and_receive_reply(REG_GPAI,0x12)
        if (len(r) != 22):
            self.log("error","readModuleValues expected 22 bytes but got {}".format(len(r)))
        else:
            # payload is 2 bytes gpai, 2 bytes for each of 6 cell voltages, 
            # 2 bytes for each of two temperatures (18 bytes of data)
            self.moduleVolt = (r[3] * 256 + r[4]) * 0.002034609
            self.cellVolt = [(r[5 + (i * 2)] * 256 + r[6 + (i * 2)]) * 0.000381493 for i in range(6)]
            self.temperatures = [tempCalc(r[17],r[18]),tempCalc(r[19],r[20])]
#       # //turning the temperature wires off here seems to cause weird temperature glitches
        # r = self.send_and_receive_reply(REG_IO_CTRL,0,True) #//turn off temperature measurement pins

    def balance_cells_above_voltage(self,v):
        # This code is translated from the cpp code to my python API
        # It's not even clear to me what "balancing" means here... what happens with a cell when it's being "balanced"? 
        # Does it just mean that during charging, some of the current bypasses the cell? 
        # ie, a more accurate term would be "bypass_cells" or "shunt_cells" ?
        # If so, then I think thius code can't work, because most of the batteries would always be "balancing".
        # The reason is that it's comparing floats, with no tolerance. Almost all cells will always be below the max. 
        # It should just be bypassing the cell with the HIGHEST voltage, no? 
        bitmask = 0
        for i in range(0,5):
            if self.cellVolt[i] > v:
                bitmask += 2**i
        # //5 second balance limit, if not triggered to balance it will stop after 5 seconds
        cpp_ignores_reply = self.send_and_receive_reply(REG_BAL_TIME,5,True)

        # //write balance state to register
        cpp_ignores_reply = self.send_and_receive_reply(REG_BAL_CTRL,bitmask,True)

        # UG: cpp code does this - reading only. But, then again ignoring the reply
        cpp_ignores_reply = self.send_and_receive_reply(REG_BAL_TIME,1,False)
        cpp_ignores_reply = self.send_and_receive_reply(REG_BAL_CTRL,1,False)
        return bitmask

class BMSBus:

    def __init__(self,device_name,logger):
        self.logger = logger
        self.device = Device(device_name, mode='b') # binary mode
        self.log("info", "Initializing BMSBus on Device {}".format(device_name))
        self.device.baudrate = 612500
        self.device.open()
        self.findBoards()

    def log(self,cat,s):
        self.logger.log(cat,s)

    def findBoards(self):
        number_of_unset_boards = 0
        finished_finding_unset_boards = False
        while finished_finding_unset_boards == False:
            r = self.send_and_receive_reply_to(0,0,1)
            if (len(r) == 5):
                number_of_unset_boards += 1
                print('board 0 replies with {}, setting ID to {}'.format(r, number_of_unset_boards))
                self.send_and_receive_reply_to(0x0, 0x3B, 0x80 + number_of_unset_boards, isWrite=True)
            elif r[0] == 0 and r[1] == 0 and r[2] == 1 and len(r) == 3:
                print('finished_finding_unset_boards, number_of_unset_boards = {}'.format(number_of_unset_boards))
                finished_finding_unset_boards = True
            else:
                print('UNEXPECTED: reply was {} length {}'.format(r, len(r)))
        if number_of_unset_boards != 0:
            print('WARNING!  if number_of_unset_boards differs from total nuber of boards you have, there may be multiple boards with the same ID.')
            print('You should manually confirm the IDs of all boards in your system, since some were already set before we started.')
            print('TODO: rewrite this program to assign board IDs differently, reset all IDs first, or make this warning more clear')

        self.boards = []
        for i in range(1,62):
            r = self.send_and_receive_reply_to(i,0,1)
            if r[0] == 2*i and r[1] == 0 and r[2] == 1 and len(r) == 3:
                pass # this just means this board does not exist
            elif len(r) != 5:
                self.log("error", "Unexpected response to init (0,1,{}): {}".format(i,hex(r)))
            else:
                self.log("debug","BMSBoard {} responded to init with {}".format(i,hex(r)))
                self.boards.append(BMSBoard(self,i,self.logger))
            time.sleep(0.005)
        print('number of boards found in total: {}'.format(len(self.boards)))
        for board in self.boards:
            board.update()

    def send_and_receive_reply_to(self,destination, command, param, isWrite = False):
        dest = 2*destination +1 if isWrite else 2*destination
        payload = bytes([dest, command, param])
        if isWrite:
            crc = genCRC(payload)
            payload += bytes([crc])
        self.device.write(payload)
        self.log("debug", "Sent: {}".format(hex(payload)))
        time.sleep(0.02)
        reply = bytearray(self.device.read(100))
        if isWrite and genCRC(reply) != 0:
            self.log("error","CRC error: Reply to {} was {}".format(hex(payload), hex(reply)))
        return(reply)
