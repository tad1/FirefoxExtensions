# this file is responsible for handling all extension complexity

import json
from pathlib import Path
from websockets import InvalidHandshake
from websockets.sync.client import connect
from .inbox import get_run_info
from .path import FOXCTL_EXTENSION_CONFIG
from .log import getLogger
from .rdp_com import rcvMsg, sendMsg
from socket import socket
from .exception import NoRunException, NoResponseWithinDeadline, ConnectionFailure, InputError
from typing import TypedDict
from urllib.parse import unquote, urlparse

logger = getLogger("ext", __name__)

class ExtensionConfig(TypedDict):
    ip: str
    port: int
    extensionId: str
    

def get_extension_config() -> ExtensionConfig:
    # huh, right here I get to see why there's so much time window bugs; like this is a good example:
    #  this makes the code flat; and a bit more readable at the cost of security/safety.  
    #  It is a potential way to crash; but "how exactly would you perform it?" is hard question.  
    #  A crack is a crack, having them will eventually break the software.  
    # I'm leaving this in a bad state because I like this comment.
    if not FOXCTL_EXTENSION_CONFIG.exists():
        raise NoRunException() 
    # note, right here is a window for a bug/attack
    with FOXCTL_EXTENSION_CONFIG.open() as config_file:
        config = json.load(config_file)
    return config

# TODO: add overload for dict type
def send(msg: str, extension_id: str = None):
    info = get_run_info()
    if info is None:
        logger.error("no-run: no webext run found; make sure you `webext run` and are in the same directory")
        raise NoRunException()
    

    config = get_extension_config()
    
    try:
        with connect(f"ws://{config['ip']}:{config['port']}") as websocket:
            websocket.send("message") # note coupling
            payload = {
                "type": "ext_send", 
                "extensionId": extension_id or config['extensionId'], 
                "message": msg
            }
            websocket.send(json.dumps(payload))
            try:
                message = websocket.recv(timeout=15) #15s, note coupling with the websock.py timeout
            except TimeoutError:
                logger.error("response timeout error")
                raise NoResponseWithinDeadline
    except (OSError, InvalidHandshake, TimeoutError) as e:
        logger.error(f"connection failed: {e}")
        raise ConnectionFailure()
        
    res = json.loads(message)
    # todo: remove this coupling
    if res['type'] == "error":
        if 'code' in res:
            # note, this is a just terrible code
            match res['code']:
                case 6:
                    raise NoResponseWithinDeadline
                case 9:
                    raise RuntimeError(res['error'])
        raise RuntimeError(res['error'])
    
    if 'reply' in res:
        return res['reply']
    return None

class ExtensionInfo(TypedDict):
    id: str
    name: str
    path: str
    temporary: bool
    persistent_background: bool
    version: str
    warnings: list[str]

def reload(extension_id: str):
    info = get_run_info()
    if info is None:
        logger.error("no-run: no webext run found; make sure you `webext run` and are in the same directory")
        raise NoRunException()
    
    _,port = info
    config = get_extension_config()

    extension_id = extension_id or config["extensionId"]
    soc = socket()
    
    try:
        soc.connect(("127.0.0.1", port))
        rcvMsg(soc) # skip greeting
        sendMsg(soc, '{"to":"root","type":"listAddons"}')
        reply = json.loads(rcvMsg(soc))
        # https://stackoverflow.com/questions/9542738/find-a-value-in-a-list#:~:text=next%28%28x%20for%20x%20in%20lst%20if%20%2E%2E%2E%29%2C%20%5Bdefault%20value%5D%29
        addon = next((addon for addon in reply["addons"] if addon["id"] == extension_id), None)
        if addon is None:
            logger.error(f"input error: no addon is present with id: {extension_id}")
            raise InputError()

        actor = addon["actor"]
        msg = f'{{"to":"{actor}","type":"reload"}}'
        sendMsg(soc, msg)
        rcvMsg(soc)
        rcvMsg(soc)
        return [extension_id]
    except (OSError, InvalidHandshake, TimeoutError) as e:
        logger.error(f"connection failed: {e}")
        raise ConnectionFailure()
    finally:
        soc.close()
    
    

def list() -> list[ExtensionInfo]:
    res = []
    _, port = get_run_info()
    soc = socket()
    soc.connect(("127.0.0.1", port))
    rcvMsg(soc) # skip greeting
    sendMsg(soc, '{"to":"root","type":"listAddons"}')
    reply = json.loads(rcvMsg(soc))
    soc.close()
    for addon in reply["addons"]:
        addon: dict = addon
        
        # note, coupling
        if addon.get("temporarilyInstalled", False) is False or addon["id"] == "foxctl-ext@local":
            continue
        
        version = None
        manifest_version = None

        url = addon.get("url")
        if url is not None:
            url = unquote(urlparse(url).path)
            # TODO: instead fetch manifest from firefox
            # https://stackoverflow.com/a/15048213 (convert file:// URL to path)
            manifest_path = Path(url) / "manifest.json"
            if manifest_path.exists():
                with manifest_path.open() as file:
                    manifest = json.load(file)
                version = manifest["version"]
                manifest_version = manifest["manifest_version"]
        
        res.append({
            "id": addon["id"],
            "name": addon["name"],
            "path": url,
            "temporary": addon["temporarilyInstalled"],
            "persistent_background": addon.get("persistentBackgroundScript"),
            "version": version,
            "manifest_version": manifest_version,
            "warnings": addon["warnings"],
        })
    
    res = sorted(res, key=lambda addon: addon["id"])
    return res