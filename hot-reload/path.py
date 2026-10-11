# This code is responsible to handle coupling between code and paths

import os
from pathlib import Path
from identity import RUN_ID
# .
# ├── firefox-hot-reload-profile
# │   └──user.js
# └── .foxctl
#     ├── log
#     │   └── <run-id>
#     │       ├── browser.log
#     │       ├── rdp.log
#     │       └── run.log
#     ├── run.json
#     └── run.lock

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

CURRENT_LOG_DIRECTORY = LOG_COLLECTION_DIRECTORY / RUN_ID
RUN_LOG_FILE = CURRENT_LOG_DIRECTORY / "run.log" 
BROWSER_LOG_FILE = CURRENT_LOG_DIRECTORY / "browser.log" 
RDP_LOG_FILE = CURRENT_LOG_DIRECTORY / "rdp.log" 



