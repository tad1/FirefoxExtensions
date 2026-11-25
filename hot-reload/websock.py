#!/usr/bin/env python

"""Echo server using the threading API."""

from websockets.sync.server import serve
from websockets import ServerConnection
from threading import Event, Lock
import queue

command_queue = queue.Queue()
command_finished = Event()
command_lock = Lock()

def handle_foxctl_ext(websocket: ServerConnection):
    while True:
        message = command_queue.get()
        websocket.send(message)
        response = next(iter(websocket)) # note, coupling with background script
        command_finished.set()

def handle_command(websocket: ServerConnection):
    # todo: add timeout
    # https://websockets.readthedocs.io/en/10.3/howto/faq.html#how-do-i-set-a-timeout-on-recv
    message = next(iter(websocket))
    with command_lock:
        # note, this is probably too much of synchronization; but it is the simplest solution for current use case (to force sync execution)
        command_finished.clear()
        command_queue.put(message)
        command_finished.wait()
    websocket.send("done")  # note, awful coupling with API
    websocket.close()

dispatch_map = {
    "foxctl-ext": handle_foxctl_ext,
    "command": handle_command
}

def connection_dispatch(websocket: ServerConnection):
    client_type = next(iter(websocket)) # note, coupling
    dispatch_map[client_type](websocket)


def server(ip, port):
    with serve(connection_dispatch, ip, port) as server:
        server.serve_forever()

if __name__ == "__main__":
    server("localshot", 8765)