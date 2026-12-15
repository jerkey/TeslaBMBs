# TeslaBMBs
python code to talk to Tesla BMS boards aka BMBs designed by Nate Martin

Forked from https://github.com/uhgall/TeslaBMS.py which was based on https://github.com/tomdebree/TeslaBMS and work done by Colin Kidder.
Runs on a raspberry pi (or anything) with FTDI cable.  TODO: change to work with any serial port, not just FTDI

# installation
* python -m venv venv
* . venv/bin/activate
* pip install -r requirements.txt # presently just pylibftdi
