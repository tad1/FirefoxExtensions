from .path import RUN_LOG_FILE, RDP_LOG_FILE
import logging
from typing import Literal

LoggerTypes = Literal["run", "browser", "rdp"]

type_file_map = {
    "run": RUN_LOG_FILE,
    "rdp": RDP_LOG_FILE
}

file_handlers: dict[LoggerTypes, logging.FileHandler] = {
}

logging.getLogger("watchdog").setLevel(logging.WARNING)


loggers_type: dict[logging.Logger, LoggerTypes] = {}

# per name
console_handlers: dict[str, logging.StreamHandler] = {}
config = {
    "console_level": logging.WARNING
}

def getLogger(type: LoggerTypes, name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    loggers_type[logger] = type
    logger.setLevel("DEBUG")
    
    if name not in console_handlers:
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(config["console_level"])
        logger.addHandler(stream_handler)
        logger.propagate = False
        console_handlers[name] = stream_handler
    return logger

def setFileHandlers():
    for logger in loggers_type:
        type = loggers_type[logger]
        
        if type not in file_handlers:
            file_path = type_file_map[type]
            file_path.parent.mkdir(parents=True, exist_ok=True)
            handler = logging.FileHandler(file_path)
            file_handlers[type] = handler
        logger.addHandler(file_handlers[type])

def setConsoleLevel(level):
    config["console_level"] = level
    for name in console_handlers:
        console_handlers[name].setLevel(level)
    


