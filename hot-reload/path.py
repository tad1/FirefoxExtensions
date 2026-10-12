# This code is responsible to handle coupling between code and paths

import os
from pathlib import Path
from identity import RUN_ID
import shutil
# .
# ├── firefox-hot-reload-profile
# │   └──user.js
# └── .foxctl
#     ├── log
#         ├── latest -> <run-id>
#     │   └── <run-id>
#     │       ├── browser.log
#     │       ├── rdp.log
#     │       └── run.log
#     ├── run.json
#     └── run.lock
# note, logs dirs will be capped to N_MAX_RUN_LOGS
N_MAX_RUN_LOGS = 10

CWD = Path(os.getcwd())
PROJECT_ROOT_DIRECTORY = Path(os.path.dirname(__file__))
PROJECT_TEMPLATE_DIRECTORY = PROJECT_ROOT_DIRECTORY / "project-template"

PROFILE_DIRECTORY = CWD / "firefox-hot-reload-profile"
USER_SETTINGS_FILE = PROFILE_DIRECTORY / "user.js"

# .foxctl
FOXCTL_DIRECTORY = CWD / ".foxctl"
RUN_FILE = FOXCTL_DIRECTORY / "run.json"
LOCK_FILE = FOXCTL_DIRECTORY / "run.lock"

# .foxctl/log
LOG_COLLECTION_DIRECTORY = FOXCTL_DIRECTORY / "log"
LATEST_LOG_DIRECTORY = LOG_COLLECTION_DIRECTORY / "latest"

CURRENT_LOG_DIRECTORY = LOG_COLLECTION_DIRECTORY / RUN_ID

RUN_LOG_FILE = CURRENT_LOG_DIRECTORY / "run.log" 
BROWSER_LOG_FILE = CURRENT_LOG_DIRECTORY / "browser.log" 
RDP_LOG_FILE = CURRENT_LOG_DIRECTORY / "rdp.log" 

def setup_dot_foxctl_dir():
    from log import getLogger
    logger = getLogger('run', __name__)
    
    FOXCTL_DIRECTORY.mkdir(parents=True, exist_ok=True)
    paths = sorted([path for path in LOG_COLLECTION_DIRECTORY.iterdir() if path != LATEST_LOG_DIRECTORY])
    for i in range(len(paths) - N_MAX_RUN_LOGS):
        logger.warning(f"removing old logs: {paths[i]}")
        shutil.rmtree(paths[i])
        
    CURRENT_LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
    if LATEST_LOG_DIRECTORY.exists():
        LATEST_LOG_DIRECTORY.unlink()
    LATEST_LOG_DIRECTORY.symlink_to(CURRENT_LOG_DIRECTORY, target_is_directory=True)
    



