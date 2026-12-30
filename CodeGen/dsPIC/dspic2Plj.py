#!/usr/bin/python3

import subprocess
import serial
import socket
import json
import time
import sys
import struct
import numpy as np

SERIAL_PORT = "/dev/ttyACM1"
BAUD = 961600

UDP_IP = "127.0.0.1"
UDP_PORT = 5005

if len(sys.argv) < 2:
    NCH = 1
else:
    NCH = int(sys.argv[1])

PACKET_SIZE = 4 * (NCH+1) # float32 = 4 byte

ser = serial.Serial(SERIAL_PORT, BAUD, timeout=1)

subprocess.Popen(["/usr/bin/plotjuggler"])
time.sleep(3)

keys = ['ts']
for n in range(0,NCH):
    sigName = "Signal " + str(n)
    keys.append(sigName)

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
st = struct.Struct((NCH+1)*'f')

while True:

    val = ser.read(PACKET_SIZE)
    data = st.unpack(val)
    vals = np.round(data, 3)    
    try:
        sendData = dict(zip(keys, vals))
        datas = json.dumps(sendData)
        datab = datas.encode('utf-8')
        sock.sendto(datab, (UDP_IP, UDP_PORT))
    except:
        pass
    
  
