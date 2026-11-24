#!/usr/bin/env python

"""Echo server using the threading API."""

from websockets.sync.server import serve
from websockets import ServerConnection
import queue

command_queue = queue.Queue()

def handle_foxctl_ext(websocket: ServerConnection):
    while True:
        message = command_queue.get()
        websocket.send(message)

def handle_command(websocket: ServerConnection):
    # todo: add timeout
    # https://websockets.readthedocs.io/en/10.3/howto/faq.html#how-do-i-set-a-timeout-on-recv
    message = next(iter(websocket))
    command_queue.put(message)
    websocket.close()

dispatch_map = {
    "foxctl-ext": handle_foxctl_ext,
    "command": handle_command
}

def connection_dispatch(websocket: ServerConnection):
    client_type = next(iter(websocket))
    dispatch_map[client_type](websocket)


def main():
    with serve(connection_dispatch, "localhost", 8765) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()