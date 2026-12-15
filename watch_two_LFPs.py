# this is a temporay hack specific to my setup.
# it watches the two modules, 1 and 2, and sends a poke to the contactors to keep them engaged until something goes out of bounds

import sys
sys.path.insert(0, './lib')
from tesla_bms import BMSBus
from tesla_bms import BMSBoard
#from relay import Relay

import time

MIN_CELL_VOLT = 2.75
MAX_CELL_VOLT = 3.65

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
    self.stats.write(",".join([str(x) for x in row]))   

log = MyLog()
bus = BMSBus(None,log) # First parameter is FTDI device, None for autodetect
#mppt = Relay(2)

mod_1_status = 0
mod_2_status = 0

print("Checking {} modules, will protect if any voltage is above {}, below {}, or hotter than {}°C".format(len(bus.boards), MAX_CELL_VOLT, MIN_CELL_VOLT, MAX_TEMP))
while True:
  for board in bus.boards:
    board.update()
    log.record_row(board.csv_list())
    board_max_volt = max(board.cellVolt)
    board_min_volt = min(board.cellVolt)
    board_max_temp = max(board.temperatures)
    if (board_max_volt > MAX_CELL_VOLT):
      print('Alert! board_max_volt is {}'.format(board_max_volt),end='  ')
    if (board_min_volt < MIN_CELL_VOLT):
      print('Alert! board_min_volt is {}'.format(board_min_volt),end='  ')
    if (board_max_temp > MAX_TEMP):
      print('Alert! board_max_temp is {}'.format(board_max_temp),end='  ')
    print(board)
  check_safety(bus)
  time.sleep(1)
