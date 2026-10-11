import os
import shutil
import subprocess
import socket
import traceback
import logging
import signal
from pathlib import Path
import json
import sys
import fcntl
import time

_user_settings = "user.js"
_profile_name = "firefox-hot-reload-profile"
_firefox_bin = "firefox"
_default_user_js = """
// those 2 are required to enable remote controll
user_pref("devtools.chrome.enabled", true);
user_pref("devtools.debugger.remote-enabled", true);
// this is one is optional; basically QoL
user_pref("devtools.debugger.prompt-connection", false);

// removes Privacy Notice tab
user_pref("toolkit.telemetry.reportingpolicy.firstRun", false);
// remove Welcome tab
user_pref("startup.homepage_welcome_url", "about:blank");
// remove distro default homepage
user_pref("browser.startup.homepage", "about:blank");
// remove Manjaro bookmarks (example)
user_pref("distribution.Manjaro.bookmarksProcessed", true);

// this one allows agents to see the console output
user_pref("devtools.console.stdout.content", true);
"""
_cwd = os.getcwd()

def handle_clear(signum, frame):
    # for some reason using print here does something terrible and the `rmtree` is never called
    #   it's a random rabbit hole maybe worth investigating in free time
    # print('clearing: Signal handler called with signal', signum)
    shutil.rmtree(_profile_name)


RUN_FILE = Path(".foxctl/run.json")
LOCK_FILE = Path(".foxctl/run.lock")
def set_dotdir():
    Path(".foxctl").mkdir(exist_ok=True)
    LOCK_FILE.touch()

def set_pdeathsig():
    # you should hate me, yes
    #  there are no good excuses for this crime; it's all the mess and I don't want to clean it
    parent = os.getppid()
    import ctypes
    libc = ctypes.CDLL("libc.so.6", use_errno=True)
    PR_SET_PDEATHSIG = 1
    libc.prctl(PR_SET_PDEATHSIG, signal.SIGTERM, 0, 0, 0)
    if parent <= 1 or os.getppid() != parent:
        os._exit(0)

# TODO: handle any path
def is_instance_running() -> bool:
    if not LOCK_FILE.exists():
        return False

    with LOCK_FILE.open() as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError: # process is running and locks the file
            return True
        
        fcntl.flock(lock_file, fcntl.LOCK_UN)
        return False

def get_run_info() -> tuple[int, int]:
    """Returns pid and port of a firefox instance running in cwd, returns None if not found

    Returns:
        tuple[int, int]: (pid, port)
    """
    
    if is_instance_running() and RUN_FILE.exists():
        with RUN_FILE.open("r") as f:
            res = json.load(f)
            return (res["pid"], res["port"])
        
    return None

def get_free_tcp_port():
    tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp.bind(('', 0))
    _, port = tcp.getsockname()
    tcp.close()
    return port

def wait_for_debugger(port, timeout=20.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        s = socket.socket()
        s.settimeout(0.5)
        try:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        finally:
            s.close()
        time.sleep(0.1)
    return False
    

def run_firefox(debugger_port, clear=True):
    print("spawned the worker!")
    
    PROFILE_PATH = Path(_profile_name)
    USER_SETTINGS = PROFILE_PATH / "user.js"
    
    set_dotdir()
    with LOCK_FILE.open() as lock_file:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            
            if clear is True and PROFILE_PATH.is_dir():
                shutil.rmtree(PROFILE_PATH)
            
            PROFILE_PATH.mkdir(exist_ok=True)
            if clear is False and USER_SETTINGS.exists():
                # preserve the existing profile
                pass 
            else:
                with open(PROFILE_PATH / "user.js", "w") as profile:
                    profile.write(_default_user_js)
                    try:
                        with open(_user_settings) as config:
                            print(f"found {_user_settings}")
                            shutil.copyfileobj(config, profile)
                    except Exception:
                        pass
            

            proc = subprocess.Popen([_firefox_bin, "-profile", os.path.join(_cwd, _profile_name), "--foreground", "--no-remote",  "--start-debugger-server", f"{debugger_port}"], preexec_fn=set_pdeathsig)
            
            DEBUGGER_TIMEOUT = 20#s
            is_ok = wait_for_debugger(debugger_port, timeout=DEBUGGER_TIMEOUT)
            if is_ok:
                with RUN_FILE.open("w") as f:
                    json.dump({"pid": proc.pid, "port": debugger_port},f)
                
                print(f"running firefox with debugger, pid:{proc.pid} at localhost:{debugger_port}")
                proc.wait()
            else:
                raise TimeoutError(f"firefox did not open the debugger port within {DEBUGGER_TIMEOUT}s (pid:{proc.pid}, port:{debugger_port})")
            
        except KeyboardInterrupt:
            print("Exception!")
            pass
        except Exception as e:
            raise e
        finally:
            RUN_FILE.unlink(missing_ok=True)
            fcntl.flock(lock_file, fcntl.LOCK_UN)
    if clear:
        print("clearing!")
        shutil.rmtree(_profile_name)

if __name__ == "__main__":
    port = get_free_tcp_port()
    run_firefox(port)