# this file is responsible for storing uncategorized stuff
import fcntl
import json

from path import LOCK_FILE, RUN_FILE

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
    """Returns pid, port, run_id of a firefox instance running in cwd, returns None if not found

    Returns:
        tuple[int, int]: (pid, port, run_id)
    """
    
    if is_instance_running() and RUN_FILE.exists():
        with RUN_FILE.open("r") as f:
            res = json.load(f)
            return (res["pid"], res["port"])
        
    return None