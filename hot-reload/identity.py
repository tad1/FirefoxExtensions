# This file is responsible for providing an unique identity across all runs
import datetime
import secrets

RUN_HASH = secrets.token_hex(2)
RUN_TIME = datetime.datetime.now() 
RUN_ID = f"{RUN_TIME.strftime("%Y%m%d-%H%M%S")}-{RUN_HASH}"