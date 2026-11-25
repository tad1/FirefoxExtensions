#!/usr/bin/env python

"""Echo server using the threading API."""

from websockets.sync.server import serve
from websockets import ServerConnection
from threading import Event, Lock
import queue

message_queue = queue.Queue()
response_queue = queue.Queue()
message_lock = Lock()

def handle_foxctl_ext(websocket: ServerConnection):
    while True:
        message = message_queue.get()
        websocket.send(message)
        response = next(iter(websocket)) # note, coupling with background script
        response_queue.put(response)

def handle_message(websocket: ServerConnection):
    # todo: add timeout
    # https://websockets.readthedocs.io/en/10.3/howto/faq.html#how-do-i-set-a-timeout-on-recv
    message = next(iter(websocket))
    with message_lock:
        # note, this is probably too much of synchronization; but it is the simplest solution for current use case (to force sync execution)
        message_queue.put(message)
        response = response_queue.get()
    websocket.send(response)
    websocket.close()

# TODO: reduce protocol to a single messeage; use 'type' field of something for dispatch
dispatch_map = {
    "foxctl-ext": handle_foxctl_ext,
    "message": handle_message
}

def connection_dispatch(websocket: ServerConnection):
    client_type = next(iter(websocket)) # note, coupling
    dispatch_map[client_type](websocket)


def server(ip, port):
    with serve(connection_dispatch, ip, port) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("closing websocket server..")
        except Exception as e:
            raise e

if __name__ == "__main__":
    server("localshot", 8765)