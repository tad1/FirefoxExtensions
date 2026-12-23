#!/usr/bin/env python
import argparse, argcomplete
import json
import os
import socket
import time

from pathlib import Path
from threading import Thread
from .run_firefox import run_firefox, get_free_tcp_port, RUN_FILE, get_run_info, LOCK_FILE, is_instance_running
from .path import PROFILE_DIRECTORY, FOXCTL_DIRECTORY, FOXCTL_EXTENSION_CONFIG, FOXCTL_EXTENSION_DIRECTORY, CWD, setup_dot_foxctl_dir
from typing import Iterable, NamedTuple
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer
from .rdp_com import sendMsg as rdp_send, rcvMsg as rdp_receive
from .websock import server as websocket_server
from .defaults import WINDOW_NAME
from .exception import InputError
import signal
import sys
from .log import getLogger

logger = getLogger("run", __name__)

def dictToMsg(dict: dict) -> str:
    return json.dumps(dict).replace(' ', '')

def sendMsg(socket, dict):
    rdp_send(socket, dictToMsg(dict))

def rcvMsg(socket):
    return json.loads(rdp_receive(socket))

class AddonDestriptor(NamedTuple):
    path: str
    id: str
    object: str
    actor: str

class AddonInstallFailed(Exception):
    pass
class FirefoxAddonsController():
    addonsDescriptors : dict[str, AddonDestriptor] = {}
    initalized = False
    port : int = None
    paths : str|Iterable[str] = None
    addonsActor : str = None
    connected = False
    CONNECTION_TIMEOUT : int = 0.4

    def __init__(self, port, paths : str|list[str]) -> None:
        self.port = port
        self.paths = [paths] if type(paths) is str else paths
        self.soc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    def _try_connect(self):
        res = self.soc.connect_ex(("127.0.0.1", self.port))
        self.connected = True if res == 0 else False
        if(res != 0):
            logger.info(f"[FirefoxAddonsController] connection refused for 127.0.0.1:{self.port}")
        else:
            logger.info(f"[FirefoxAddonsController] connected to remote debugger at 127.0.0.1:{self.port}")

    # note, ugly couping with `try_init` collapse to a single function
    def init(self):
        while(not self.connected):
            self._try_connect()
            time.sleep(self.CONNECTION_TIMEOUT)
        self.installAllTempAddons()

    def try_init(self) -> bool:
        """
        Returns:
            bool: true on successful initialization
        """
        self._try_connect()
        if self.connected:
            self.installAllTempAddons()
        
        return self.connected

    def installAllTempAddons(self):
        for path in self.paths:
            self.installTempAddon(path)

    def _setAddonsActor(self):
        assert self.connected is True

        sendMsg(self.soc, {'to': 'root', 'type': 'getRoot'})
        rcvMsg(self.soc) # ignore the browser greeting
        root = rcvMsg(self.soc)
        if(root['addonsActor']):
            self.addonsActor = root['addonsActor']

    def installTempAddon(self, path):
        path = os.path.abspath(path)
        assert self.connected is True
        
        if(self.addonsActor is None):
            self._setAddonsActor()

        sendMsg(self.soc, {'to': self.addonsActor, 'type': 'installTemporaryAddon', 'addonPath': path, 'openDevTools':'true'})
        resp = rcvMsg(self.soc) # ignore {'from': 'root', 'type': 'addonsChanged'}
        while(resp["from"] != self.addonsActor):
            resp = rcvMsg(self.soc)

        logger.debug(resp)
        if "error" in resp:
            logger.error(resp["message"])
            raise AddonInstallFailed(resp["message"])
        
        assert resp['addon'] is not None
        
        logger.info(f"installed temporary addon from: {path}")

        addon = resp['addon']
        id = addon['id']

        sendMsg(self.soc, {'to': 'root', 'type':'listAddons'})
        resp = rcvMsg(self.soc)
        addon_iterator = filter(lambda obj : obj['id'] == id, resp['addons'])
        addon = next(addon_iterator)
        self.addon = addon
        self.addonsDescriptors[path] = AddonDestriptor(path, id, addon, addon['actor'])

    def reload(self, path):
        if(self.addonsDescriptors[path]):
            sendMsg(self.soc, {'to': self.addonsDescriptors[path].actor, 'type': 'reload'})





class WatchdogHandler(FileSystemEventHandler):
    IGNORED_PATHS = [FOXCTL_DIRECTORY, PROFILE_DIRECTORY]
    ABS_IGNORED_PATHS = [str(path.resolve()) for path in IGNORED_PATHS]
    
    addonController : FirefoxAddonsController    
    path : str
    def __init__(self, addonController, path) -> None:
        super().__init__()
        self.addonController = addonController
        self.path = path
    
    def on_closed(self, event):
        if(os.path.abspath(event.src_path).startswith(tuple(self.ABS_IGNORED_PATHS))):
            return
        logger.info(event)
        self.addonController.reload(self.path)

def run_firefox_wrapper(port, clear, window_name=WINDOW_NAME):
    return run_firefox(port, clear, window_name=window_name)


RUN_EXIT_CODES = {
    "exited normally":0,
    "another run already active":3,        
    "the browser did not come up":4,
    "no response within the deadline": 6,
    "addon install failed":7,
}

class LockFailed(Exception):
    pass

class FirefoxFailed(Exception):
    pass



# Source - https://stackoverflow.com/a/66292378
# Posted by cebor, modified by community. See post 'Timeline' for change history
# Retrieved 2026-10-11, License - CC BY-SA 4.0

class RaisingThread(Thread):
  def run(self):
    self._exc = None
    try:
      super().run()
    except Exception as e:
      self._exc = e

  def join(self, timeout=None):
    super().join(timeout=timeout)
    if self._exc:
      raise self._exc

# TODO: move to more suitable place
def get_extension_id(path):
    manifest_path = Path(path) / "manifest.json"
    if not manifest_path.exists():
        logger.error(f"no `manifest.json` found in {path}")
        raise InputError()
    with manifest_path.open() as manifest_file:
        manifest = json.load(manifest_file)
    # note, works only for firefox and that's fine
    return manifest["browser_specific_settings"]["gecko"]["id"]
    

def main(paths=[os.getcwd()], clear=False, window_name=WINDOW_NAME) -> int:
    try:
        setup_dot_foxctl_dir()
        port = get_free_tcp_port()
        
        websocket_port = get_free_tcp_port()
        extension_id = get_extension_id(paths[0])
        # TODO: get first extension path, and retrieve the id
        websocket_config = {
            "extensionId": extension_id,
            "ip": "127.0.0.1",
            "port": websocket_port
        }
        with open(FOXCTL_EXTENSION_CONFIG, "w") as config_file:
            json.dump(websocket_config, config_file)
        
        
        addonController = FirefoxAddonsController(port, paths=paths+[FOXCTL_EXTENSION_DIRECTORY])

        watchdogs : list[Observer] = []
        for path in paths:
            wdgHanlder = WatchdogHandler(addonController, path)
            observer = Observer()
            observer.schedule(event_handler=wdgHanlder, path=path, recursive=True)
            watchdogs.append(observer)
        
        if is_instance_running():
            if (info := get_run_info()) is not None:
                pid = info[0]
            else:
                pid = "unknown"
            logger.error(f"cannot acquire lock file in {LOCK_FILE.absolute()}, firefox instance is already running with PID:{pid}")
            raise LockFailed(f"a firefox instance is already running at current directory with PID:{pid}")
                
        # note, there's a race condition here between a check and lock acquire; in a proper code you'd need to keep this atomic, but I don't care about it here
        
        firefox = RaisingThread(target=run_firefox_wrapper, args=(port, clear, window_name), daemon=True)
        def teardown(signum, frame):
            signal.signal(signum, signal.SIG_DFL)
            RUN_FILE.unlink(missing_ok=True)
            sys.exit(128+signum)
            
        signal.signal(signal.SIGTERM, teardown)
        signal.signal(signal.SIGHUP, teardown)
        
        websocket = RaisingThread(target=websocket_server, args=("127.0.0.1", websocket_port), daemon=True)
        
        
        firefox.start()
        websocket.start() # TODO: handle cleanup
        while not addonController.try_init():
            try:
                firefox.join(0.1)
                if not firefox.is_alive():
                    logger.error("the browser exited before the debugger became reachable")
                    raise FirefoxFailed()
            except TimeoutError as e:
                logger.error(e.args[0])
                raise TimeoutError()
            except FileNotFoundError:
                logger.error("could not launch 'firefox': No such file or directory (is it on PATH?)")
                raise FirefoxFailed()
            except Exception as e:
                logger.error(f"failed at launching firefox: {e}")
                raise FirefoxFailed()
            
        [observer.start() for observer in watchdogs]
        
        try:
            firefox.join()
        except KeyboardInterrupt:
            # I have no idea; why this works. 
            # It appears that simply ignoring KeyboardInterrupt sends the signal to the firefox process
            pass 
        print("closed firefox!")
        [observer.stop() for observer in watchdogs]
        print("finished!")
    except LockFailed:
        return RUN_EXIT_CODES['another run already active']
    except InputError:
        return RUN_EXIT_CODES["addon install failed"]
    except AddonInstallFailed:
        return RUN_EXIT_CODES['addon install failed']
    except FirefoxFailed:
        return RUN_EXIT_CODES['the browser did not come up']
    except TimeoutError:
        return RUN_EXIT_CODES['no response within the deadline']
    return RUN_EXIT_CODES["exited normally"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('path', type=str, nargs="*", default=[os.getcwd()])
    parser.add_argument('--log', type=str, required=False, default="WARNING", choices=["DEBUG", "INFO", "WARNING", "WARN", "ERROR", "CRITICAL"])
    parser.add_argument('-n', action='store_true')
    argcomplete.autocomplete(parser)
    args = parser.parse_args()

    log_numeric_level = getattr(logger, args.log)
    logger.basicConfig(level=log_numeric_level)
    main(paths=args.path, clear=(not args.n))