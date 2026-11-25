# this file is responsible for handling all extension complexity

import json
from websockets.sync.client import connect
from path import FOXCTL_EXTENSION_CONFIG

# TODO: add overload for dict type
def send(msg: str):
    with FOXCTL_EXTENSION_CONFIG.open() as config_file:
        config = json.load(config_file)
    
    with connect(f"ws://{config['ip']}:{config['port']}") as websocket:
        websocket.send("message") # note coupling
        payload = {
            "type": "ext_send", 
            "extensionId": config['extensionId'], 
            "message": msg
        }
        websocket.send(json.dumps(payload))
        message = websocket.recv()
    res = json.loads(message)
    # todo: remove this coupling
    if res['type'] == "error":
        # TODO: make proper error handling
        raise RuntimeError
    
    