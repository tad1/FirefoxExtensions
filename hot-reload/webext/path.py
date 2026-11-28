# This code is responsible to handle coupling between code and paths

import os
from pathlib import Path
from .identity import RUN_ID
import shutil
# .
# ├── firefox-hot-reload-profile
# │   └──user.js
# └── .foxctl
#     ├── log
#     │   ├── latest -> <run-id>
#     │   └── <run-id>
#     │       ├── browser.log
#     │       ├── rdp.log
#     │       └── run.log
#     ├── foxctl-ext
#     │   └── ...   
#     ├── run.json
#     └── run.lock
# note, logs dirs will be capped to N_MAX_RUN_LOGS
N_MAX_RUN_LOGS = 10

CWD = Path(os.getcwd())
PROJECT_ROOT_DIRECTORY = Path(os.path.dirname(__file__))
PROJECT_TEMPLATE_DIRECTORY = PROJECT_ROOT_DIRECTORY / "project-template"

# this approach doesn't work well when using more than one file
FOXCTL_EXTENSION_TEMPLATE_DIRECTORY = PROJECT_ROOT_DIRECTORY / "foxctl-ext"
MANIFEST_TEMPLATE = FOXCTL_EXTENSION_TEMPLATE_DIRECTORY / "manifest.json"
BACKGROUND_SCRIPT_TEMPLATE = FOXCTL_EXTENSION_TEMPLATE_DIRECTORY / "background.js"

PROFILE_DIRECTORY = CWD / "firefox-hot-reload-profile"
USER_SETTINGS_FILE = PROFILE_DIRECTORY / "user.js"

# .foxctl
FOXCTL_DIRECTORY = CWD / ".foxctl"
RUN_FILE = FOXCTL_DIRECTORY / "run.json"
LOCK_FILE = FOXCTL_DIRECTORY / "run.lock"

# .foxctl/log
LOG_COLLECTION_DIRECTORY = FOXCTL_DIRECTORY / "log"
LATEST_LOG_DIRECTORY = LOG_COLLECTION_DIRECTORY / "latest"

# .foxctl/foxctl-ext
FOXCTL_EXTENSION_DIRECTORY = FOXCTL_DIRECTORY / "foxctl-ext"
FOXCTL_EXTENSION_CONFIG = FOXCTL_EXTENSION_DIRECTORY / "config.json"
FOXCTL_EXTENSION_MANIFEST = FOXCTL_EXTENSION_DIRECTORY / "manifest.json"
FOXCTL_EXTENSION_BACKGROUND_SCRIPT = FOXCTL_EXTENSION_DIRECTORY / "background.js"


CURRENT_LOG_DIRECTORY = LOG_COLLECTION_DIRECTORY / RUN_ID

RUN_LOG_FILE = CURRENT_LOG_DIRECTORY / "run.log" 
BROWSER_LOG_FILE = CURRENT_LOG_DIRECTORY / "browser.log" 
RDP_LOG_FILE = CURRENT_LOG_DIRECTORY / "rdp.log" 

def setup_dot_foxctl_dir():
    from .log import getLogger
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
    
    FOXCTL_EXTENSION_DIRECTORY.mkdir(parents=True, exist_ok=True)
    MANIFEST_TEMPLATE.copy(FOXCTL_EXTENSION_MANIFEST)
    BACKGROUND_SCRIPT_TEMPLATE.copy(FOXCTL_EXTENSION_BACKGROUND_SCRIPT)
    
    



