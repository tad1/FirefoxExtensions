# This file is responsible for providing functionality of 
#   stateless remote debugging protocol communication with browser

# This loads as a additional processs along the firefox
#   It runs as long as it isn't interrupted
#   At each stage it uses blocking read to read the 
import socket
import time    
import socketserver
import json
from .log import getLogger

run_logger = getLogger("run", __name__)
rdp_logger = getLogger("rdp", __name__)

def sendMsg(socket: socket.socket, req: str):
    try:
        json.loads(req)
    except json.decoder.JSONDecodeError as e:
        run_logger.error(f"input error: malformed JSON line: {req}{e}")
        raise
    
    msg = f"{len(req.encode())}:" + req
    rdp_logger.info(req)
    socket.send(msg.encode())

def rcvMsg(socket: socket.socket):
    resp = ''
    num_buffer = bytearray()
    MAX_NUM_BUFF_SIZE = 10
    try:
        data = socket.recv(1)
        if data == b'':
            run_logger.error("[rcvMsg]: connection was closed")
            raise ConnectionAbortedError
        char = data[0]
        n_char = 0
        while char != ord(':'):
            num_buffer.append(char)
            char = socket.recv(1)[0]
            n_char += 1
            if(n_char >= MAX_NUM_BUFF_SIZE):
                run_logger.error("[rcvMsg]: bad input")
                raise
        
        expected_bytes = int(num_buffer.decode())

        resp = socket.recv(expected_bytes)
        resp = resp.decode()
        rdp_logger.info(resp)
    except ConnectionError:
        raise
    finally:
        pass
    return resp


class SendCommandRelayHandler(socketserver.BaseRequestHandler):
    def __init__(self, firefox_socket: socket.socket, *args, **keys):
        super().__init__(*args, **keys)
        self.firefox_socket = firefox_socket        
    
    def handle(self):
        data = self.request.recv(1024)
        self.firefox_socket.sendall(data)
        

class FirefoxCommunicationController():
    initalized = False
    port : int = None
    connected = False
    CONNECTION_TIMEOUT : int = 0.4

    def __init__(self, port) -> None:
        self.port = port
        self.soc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # https://stackoverflow.com/questions/5480456/proper-way-to-add-functionality-to-handle-in-a-python-tcp-server
        self.serv = socketserver.TCPServer(('', 0), lambda *args, **kwargs: SendCommandRelayHandler(self.soc, *args, **kwargs))
        
        _, port = self.serv.socket.getsockname()
        with open(".webext.port", "w") as f:
            f.write(str(port))
    
    
    def _try_connect(self):
        res = self.soc.connect_ex(("127.0.0.1", self.port))
        self.connected = True if res == 0 else False
        if(res != 0):
            run_logger.info(f"[FirefoxCommunicationController] connection refused for 127.0.0.1:{self.port}")
        else:
            run_logger.info(f"[FirefoxCommunicationController] connected to remote debugger at 127.0.0.1:{self.port}")

    def run(self):
        while(not self.connected):
            self._try_connect()
            time.sleep(self.CONNECTION_TIMEOUT)
        
        
        self.serv.serve_forever()
        self.serv.server_close()
            
    


