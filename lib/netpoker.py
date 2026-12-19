import socket

class Netpoker:
    def __init__(self, address, port): # Create TCP socket and connect to server
        self.addressport = (address, port)

    def poke(self, contents): # Send data
        #print('contents {}'.format(type(contents)))
        self.client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        #print('add {} port {}'.format(type(address),type(port)))
        self.client.connect(self.addressport)
        self.client.settimeout(0.1) # this is for receive i think
        self.client.sendall(bytes(contents)) # must be bytes, not string
        # Receive response
        try:
            response = self.client.recv(1024)
        except:
            response = ''
        self.client.close()
        return response
