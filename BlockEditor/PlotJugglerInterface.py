#!/usr/bin/python3

import sys
import os

from supsisim.qtvers import *
from supsisim.const import path
from supsisim.runtime.frame import FrameParser, parseDatagram

import time
import threading
import numpy as np
import struct
import serial as ser
import socket
import json

SER = 1
SER4 = 2
TCP = 3
UDP = 4

form_class = uic.loadUiType(os.path.join(path, 'BlockEditor', 'PlotJugglerIntf.ui'))[0]

class ser_rcvServer(threading.Thread):
    def __init__(self, mainw):
        threading.Thread.__init__(self)
        self.mainw = mainw
        self.N = self.mainw.N
        self.st = struct.Struct(self.N*'d')
        self.daemon = True
       
    def run(self):
        portName =  self.mainw.edSerPort.text()
        baudN = self.mainw.serBaudRate.currentIndex()
        baudRate = self.mainw.serBaudRate.itemText(baudN)

        self.port = ser.Serial(portName, baudRate)
        self.mainw.port = self.port
        T = 0.0
        L = 8*self.N
        
        while self.mainw.ServerActive==1:
            val = self.port.read(L)
            data = self.st.unpack(val)
            
            self.mainw.setData(data)

        self.readThreadCleanup(SER)

class ser_rcvServer4bytes(threading.Thread):
    def __init__(self, mainw):
        threading.Thread.__init__(self)
        self.mainw = mainw
        self.N = self.mainw.N
        self.st = struct.Struct(self.N*'d')
        self.daemon = True
       
    def run(self):
        portName = self.mainw.ed4SerPort.text()
        baudN = self.mainw.ser4BaudRate.currentIndex()
        baudRate = self.mainw.ser4BaudRate.itemText(baudN)

        self.port = ser.Serial(portName, baudRate)
        self.mainw.port = self.port
        T = 0.0
        L = 4*self.N
        
        while self.mainw.ServerActive==1:
            val = self.port.read(L)
            data = self.st.unpack(val)            
            self.mainw.setData(data)
            
        self.readThreadCleanup(SER4)

class tcp_rcvServer(threading.Thread):
    def __init__(self, mainw):
        threading.Thread.__init__(self)
        self.mainw = mainw
        self.N = self.mainw.N
        self.daemon = True

    def run(self):
        portNum = int(self.mainw.edTcpPort.text())

        self.port = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.mainw.port = self.port
        
        self.port.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.port.settimeout(0.5)
       
        T = 0.0
        L = 4096
        try:
            self.port.bind(('', portNum))
            self.port.listen(5)
        except:
            ret = QMessageBox.warning(self.mainw, '', 'Port already in use, please close it',
                                      QMessageBox.StandardButton.Ok, QMessageBox.StandardButton.Ok)
            return

        while self.mainw.ServerActive==1:
            try:
                conn, addr = self.port.accept()
                conn.settimeout(0.5)
                parser = FrameParser(self.mainw.NSig)
                while self.mainw.ServerActive == 1:
                    try:
                        chunk = conn.recv(L)
                        if (len(chunk) == 0):
                            conn.close()
                            break
                        for t, vals in parser.feed(chunk):
                            self.mainw.setFrame(t, vals)
                    except socket.timeout:
                        if self.mainw.ServerActive == 0:
                            conn.close()
                            break
            except socket.timeout:
                # timeout accept: catch the exception only
                pass

        print("End TCP")
        self.port.close()
        self.mainw.readThreadCleanup(TCP)
            
class udp_rcvServer(threading.Thread):
    def __init__(self, mainw):
        threading.Thread.__init__(self)
        self.mainw = mainw
        self.N = self.mainw.N
        self.daemon = True

    def run(self):
        portNum = int(self.mainw.edUdpPort.text())

        self.port = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.mainw.port = self.port
        self.port.settimeout(0.5)
        
        try:
           self.port.bind(('0.0.0.0', portNum))
        except:
            ret = QMessageBox.warning(self.mainw, '', 'Port already in use, please close it',
                                      QMessageBox.StandardButton.Ok, QMessageBox.StandardButton.Ok)
            return
        L = 65536
        while self.mainw.ServerActive == 1:
            try:
                buf, addr = self.port.recvfrom(L)
                info = 'recvfrom ' + len(buf).__str__()
                if (len(buf) == 0):
                    break

                fr = parseDatagram(buf, self.mainw.NSig)
                if fr is not None:
                    self.mainw.setFrame(fr[0], fr[1])
            except socket.timeout:
                if self.mainw.ServerActive == 0:
                    break

        print("End UDP")
        self.port.close()
        self.mainw.readThreadCleanup(UDP)

class MainWindow(QMainWindow, form_class):
    def __init__(self):
        QMainWindow.__init__(self)
        self.setupUi(self)
        self.setFixedSize(686, 400)
          
        self.connect_widget()        
        self.ServerActive = 0
        self.fname = ''
 
    def connectJuggler(self):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        
    def connect_widget(self):
        self.pbStart_ser.clicked.connect(lambda: self.pbServerClicked(SER))
        self.pbStart_ser4.clicked.connect(lambda: self.pbServerClicked(SER4))
        self.pbStart_tcp.clicked.connect(lambda: self.pbServerClicked(TCP))
        self.pbStart_udp.clicked.connect(lambda: self.pbServerClicked(UDP))
        self.ckTimeEnabled.stateChanged.connect(self.ckTimeEnabled_stateChanged)
        self.actionOpen.triggered.connect(self.openFile)
        self.actionSave.triggered.connect(self.saveFile)
        self.actionSave_As.triggered.connect(self.saveAsFile)
        self.sbNsig.valueChanged.connect(self.sbNsigValue)
        self.tableSig.setColumnWidth(0, 150)

    def setFields(self, fname):
        f = open(fname,'r')
        msg = f.read()
        f.close()
        dataUI = json.loads(msg)
        
        self.sbNsig.setValue(int(dataUI['nSig']))
        if dataUI['ckTime'] == '1':
            self.ckTimeEnabled.setEnabled(True)
        else:
            self.ckTimeEnabled.setEnabled(False)
        
        self.ed_timeName.setText(dataUI['timeName'])
        self.ed_PJ_IP.setText(dataUI['PJIP'])
        self.ed_PJ_Port.setText(dataUI['PJPort'])
        N = self.sbNsig.value()
        self.tableSig.setRowCount(N)
        self.tableSig.setColumnCount(1)
        
        names = dataUI['sigTable']
        for n in range(0,N):
            item = QTableWidgetItem(names[n])
            self.tableSig.setItem(n,0, item)
        
        self.edSerPort.setText(dataUI['serPort'])
        self.serBaudRate.setCurrentIndex(int(dataUI['baudRate']))
        self.ed4SerPort.setText(dataUI['ser4Port'])
        self.ser4BaudRate.setCurrentIndex(int(dataUI['baud4Rate']))
        self.edTcpPort.setText(dataUI['tcpPort'])
        self.edUdpPort.setText(dataUI['udpPort'])
        
    def getFields(self, fname):
        dataUI = {'nSig' : self.sbNsig.text()}
        if self.ckTimeEnabled:
           dataUI['ckTime'] = '1'
        else:
           dataUI['ckTime'] = '0'
        dataUI['timeName'] = self.ed_timeName.text()
        dataUI['PJIP'] = self.ed_PJ_IP.text()
        dataUI['PJPort'] = self.ed_PJ_Port.text()
        
        N = self.sbNsig.value()
        names = []
        for n in range(0,N):
            sigName = self.tableSig.item(n, 0)
            if sigName is None:
                sigName = "Signal " + str(n)
            else:
                sigName = sigName.text()
            names.append(sigName)

        dataUI['sigTable'] = names
        dataUI['serPort'] = self.edSerPort.text()
        dataUI['baudRate'] = self.serBaudRate.currentIndex()
        dataUI['ser4Port'] = self.ed4SerPort.text()
        dataUI['baud4Rate'] = self.ser4BaudRate.currentIndex()
        dataUI['tcpPort'] = self.edTcpPort.text()
        dataUI['udpPort'] = self.edUdpPort.text()
        
        f = open(fname,'w')
        js = json.dumps(dataUI)
        f.write(js)
        f.close()
        
    def openFile(self):
        filename, _ = QFileDialog.getOpenFileName(self, 'Open','.' , filter='*.json')

        if filename != '':
            self.fname = filename
            self.setFields(filename)
            
    def saveFile(self):
        if self.fname == '':
            filename, _ = QFileDialog.getSaveFileName(self,'Save', self.fname,  filter='*.json')
            if filename.find('.json') == -1:
                 self.fname =  filename + '.json'
            else:
                self.fname = filename
                
        if self.fname != '':
            d = self.getFields(self.fname)

    def saveAsFile(self):
        filename, _ = QFileDialog.getSaveFileName(self,'Save As ...', self.fname,  filter='*.json')
        if filename.find('.xblk') == -1:
            self.fname =  filename + '.json'
        else:
            self.fname = filename
                
        if self.fname != '':
            d = self.getFields(self.fname)

    def sbNsigValue(self):
        self.tableSig.setRowCount(self.sbNsig.value())
        self.tableSig.setColumnWidth(0, 150)

    def setFrame(self, t, values):
        # Frame from a TCP/UDP sender block: time goes first when 'time enabled'.
        if self.ckTimeEnabled.isChecked():
            self.setData((t,) + tuple(values))
        else:
            self.setData(tuple(values))

    def setData(self, data):
        vals = np.round(data, 3)
        try:
            self.sendData = dict(zip(self.keys, vals))
            datas = json.dumps(self.sendData)
            datab = datas.encode('utf-8')
            self._sock.sendto(datab, (self._host, self._port))
        except:
            pass
        
    def pbServerClicked(self, porttype):
        if self.ServerActive == 0:    
            self.N = self.sbNsig.value()
            self.NSig = self.N
            if self.ckTimeEnabled.isChecked():
                self.N += 1
                self.pjTs = self.ed_timeName.text()
                
            self._host = self.ed_PJ_IP.text()
            self._port = int(self.ed_PJ_Port.text())
        
            self.connectJuggler()        
            
            if self.ckTimeEnabled.isChecked():
                self.keys = ['ts']
            else: 
                self.keys = []
            for n in range(0,self.NSig):
                sigName = self.tableSig.item(n, 0)
                if sigName is None:
                    sigName = "Signal " + str(n)
                else:
                    sigName = sigName.text()
                self.keys.append(sigName)
                 
            vals = np.zeros(self.N)
            self.sendData = dict(zip(self.keys, vals))
            
            if porttype == SER:
                self.pbStart_ser.setText('Stop Server')
            elif porttype == SER4:
                self.pbStart_ser4.setText('Stop Server')
            elif porttype == TCP:
                self.pbStart_tcp.setText('Stop Server')
            else:
                self.pbStart_udp.setText('Stop Server')
            self.ServerActive = 1
            
            if porttype == SER:
                self.th = ser_rcvServer(self)
            elif porttype == SER4:
                self.th = ser_rcvServer4bytes(self)
            elif porttype == TCP:
                self.th = tcp_rcvServer(self)
            else:
                 self.th = udp_rcvServer(self)               
            self.th.start()
            
        else:
            if porttype == SER:
                self.pbStart_ser.setText('Start Server')
                self.pbStart_ser.setEnabled(False)
            elif porttype == SER4:
                self.pbStart_ser4.setText('Start Server')
                self.pbStart_ser4.setEnabled(False)
            elif porttype == TCP:
                self.pbStart_tcp.setText('Start Server')
                self.pbStart_tcp.setEnabled(False)
            elif porttype == UDP:
                self.pbStart_udp.setText('Start Server')
                self.pbStart_udp.setEnabled(False)
            self.ServerActive = 0

    def readThreadCleanup(self, porttype):
        if porttype == SER:
            self.pbStart_ser.setEnabled(True)
        if porttype == SER4:
            self.pbStart_ser4.setEnabled(True)
        elif porttype == TCP:
            self.pbStart_tcp.setEnabled(True)
        elif porttype == UDP:
            self.pbStart_udp.setEnabled(True)

    def ckTimeEnabled_stateChanged(self):
        if self.ckTimeEnabled.isChecked():
            self.ed_timeName.setEnabled(True)
        else:
            self.ed_timeName.setEnabled(False)
           
    def closeEvent(self,event):          
        try:
            self.port.shutdown()
        except:
            pass
            
        try:
            self.port.close()
        except:
            print('Port close failed')
       
        event.accept()
                    
app = QApplication(sys.argv)
frame = MainWindow()
frame.show()
sys.exit(app.exec())


