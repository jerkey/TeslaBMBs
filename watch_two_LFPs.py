# this is a temporay hack specific to my setup.
# it watches the two modules, 1 and 2, and sends a poke to the contactors to keep them engaged until something goes out of bounds

import sys
sys.path.insert(0, './lib')
from netpoker import Netpoker
from tesla_bms import BMSBus
from tesla_bms import BMSBoard
#from relay import Relay
from readserialline import Ampmeter

import time

MIN_CELL_VOLT = 2.75
MAX_CELL_VOLT = 3.65
BALANCE_CELL_V = 3.40

MAX_TEMP = 60

def check_safety(bus):
  global_max_volt = max([max(board.cellVolt) for board in bus.boards])
  if global_max_volt > (MAX_CELL_VOLT * 1.02):
    log.record_row('global_max_volt is {}, aborting'.format(global_max_volt))
    exit(1)

  global_max_t = max([max(board.temperatures) for board in bus.boards])
  if global_max_t > (MAX_TEMP * 1.1):
    log.record_row('global_max_t is {}, aborting'.format(global_max_t))
    exit(2)

  global_min_volt = min([min(board.cellVolt) for board in bus.boards])
  if global_min_volt < (MIN_CELL_VOLT * 0.95):
    log.record_row('global_min_volt is {}, aborting'.format(global_min_volt))
    exit(3)

def time_stamp():
  return(time.strftime("%Y-%m-%d-%H.%M.%S", time.gmtime()))

class MyLog:

  def __init__(self):
    self.out = open("log/{}.txt".format(time_stamp()), "w")
    self.stats = open("log/{}.csv".format(time_stamp()), "w")

  def log(self,cat,s):
    line = "{}, {}, {}\n".format(time_stamp(),cat,s)
    self.out.write(line)
    if not cat == "debug" and not cat == "info":
       print(line)

  def record_row(self,row):
    self.stats.write(",".join([str(x) for x in row])+'\n')

log = MyLog()
poker = Netpoker('172.16.0.1', 2222)
bus = BMSBus(None,log) # First parameter is FTDI device, None for autodetect
#mppt = Relay(2)
ampmeter = Ampmeter('/dev/serial/by-id/usb-Arduino_LLC_Arduino_Micro-if00')

board_state = ['UNCHECKED' for x in range(62 + 1)]   # list of boards #1 - #62

CONTACTOR_CLOSE_COMMANDS = [b'',b'plus1',b'minus1']  # commands to send to close contactors (board 0 doesnt exist)
CONTACTOR_OPEN_COMMANDS =  [b'',b'plus0',b'minus0']  # commands to send to open contactors (board 0 doesnt exist)

print("Checking {} modules, will protect if any voltage is above {}, below {}, or hotter than {}°C".format(len(bus.boards), MAX_CELL_VOLT, MIN_CELL_VOLT, MAX_TEMP))
while True:
  for board in bus.boards:
    board.update()
    log.record_row(board.csv_list())
    board_max_volt = max(board.cellVolt)
    board_min_volt = min(board.cellVolt)
    board_max_temp = max(board.temperatures)
    reasons_to_open_contactor = 0
    if (board_max_volt > MAX_CELL_VOLT):
      reasons_to_open_contactor += 1
      print('Alert! board_max_volt is {}'.format(board_max_volt),end='  ')
    if (board_min_volt < MIN_CELL_VOLT):
      reasons_to_open_contactor += 1
      print('Alert! board_min_volt is {}'.format(board_min_volt),end='  ')
    if (board_max_temp > MAX_TEMP):
      reasons_to_open_contactor += 1
      print('Alert! board_max_temp is {}'.format(board_max_temp),end='  ')
    if not board_min_volt > BALANCE_CELL_V:
        print(' {:06b}'.format(board.balance_cells_above_voltage(BALANCE_CELL_V))[::-1], end='') # print bitmask (LSB first)
    match board_state[board.address]:
        case 'UNCHECKED':
            if reasons_to_open_contactor == 0:
                poker.poke(CONTACTOR_CLOSE_COMMANDS[board.address])
                board_state[board.address] = 'CLOSED'
            else:
                board_state[board.address] = 'NOTPASS'
        case 'CLOSED':
            if reasons_to_open_contactor != 0:  # there was a problem, we must open contactors
                poker.poke(CONTACTOR_OPEN_COMMANDS[board.address])
                board_state[board.address] = 'OPENED'
    print(ampmeter.read(), end='	')
    print(board_state[board.address] + '	' + str(board))
    poker.poke(b'')
  check_safety(bus)
  time.sleep(1)
