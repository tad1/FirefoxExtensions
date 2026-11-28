# This file is responsible for providing an unique identity across all runs
import datetime
import secrets
import json

# hidden coupling with `path.py`, required to break dependency cycle
# TODO: refactor this
from pathlib import Path
import fcntl

CWD = Path.cwd()
RUN_JSON_PATH = CWD / ".foxctl" / "run.json"
LOCK_FILE = RUN_LOCK_PATH = CWD / ".foxctl" / "run.lock"

# hidden coupling with `run_firefox.py`, required to break dependency cycle
# TODO: refactor this
def is_instance_running():
    if not LOCK_FILE.exists():
        return False
    else:
        with LOCK_FILE.open() as lock_file:
            try:
                fcntl.flock(lock_file, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError: # process is running and locks the file
                return True
            
            fcntl.flock(lock_file, fcntl.LOCK_UN)
            return False

def generate_run_id():
    hash = secrets.token_hex(2)
    time = datetime.datetime.now() 
    id = f"{time.strftime("%Y%m%d-%H%M%S")}-{hash}"
    return id


if is_instance_running() and RUN_JSON_PATH.exists():
    with RUN_JSON_PATH.open() as f:
        res = json.load(f)
        if "id" in res:
            RUN_ID = res["id"]
        else:
            RUN_ID = generate_run_id()
else:
    RUN_ID = generate_run_id()


