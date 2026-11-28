#!/usr/bin/env python
import argparse
import argcomplete
from sys import stdin, stderr
from .rdp_com import sendMsg, rcvMsg
import socket
import threading
import select
import os
import json
import sys
from collections import Counter
from .run_firefox import get_run_info
from .log import getLogger
from .ext import send, list, reload
from .exception import ConnectionFailure, InputError, NoRunException, NoResponseWithinDeadline

logger = getLogger("run", __name__)



RECEIVER_EXIT_CODE = {
    "completed": 0,
    "unknown": 5,
    "closed": 6
}

def receive(soc, wake_r: socket.socket, script_finished: threading.Event, connection_error: threading.Event, sent_fences: Counter, system_fences: Counter, received_fences: Counter) -> int:
    def processing_finished():
        return script_finished.is_set() and len(sent_fences - received_fences) == 0
    def supress_print(key):
        return "requestTypes" in res and received_fences[key] > sent_fences[key] - system_fences[key]
    while True:
        ready, _, _ = select.select([soc, wake_r], [], [])
        if soc in ready:
            try:
                res_str = rcvMsg(soc)
            except ConnectionAbortedError:
                connection_error.set()
                return RECEIVER_EXIT_CODE["closed"]
            res = json.loads(res_str)

            if "requestTypes" in res or ("error" in res and res["error"] == "noSuchActor"):
                sender = res["from"]
                received_fences[sender] += 1

                if not supress_print(sender):
                    print(res_str)
                elif processing_finished():
                    # got results from all targets
                    return RECEIVER_EXIT_CODE["completed"]
            else:
                print(res_str)
                
        # NOTE, this code is quite unreadable; state machine would be more clear
        if wake_r in ready:
            if wake_r.fileno() == -1:
                # socket was .close() by main thread
                return RECEIVER_EXIT_CODE["unknown"]
            
            wake_r.recv(1)
            if not script_finished.is_set():
                # error occured during script processing
                return RECEIVER_EXIT_CODE["unknown"]
            elif processing_finished():
                return RECEIVER_EXIT_CODE["completed"]


EXT_SEND_EXIT_CODE = {
    "completed": 0,
    "did not run": 3,
    "connection failure": 4,
    "connection closed": 5,
    "no response within the deadline": 6,
    "input error": 7,
    "internal error": 8,
    "refused": 9
    
}

def ext_send(args) -> int:
    try:
        reply = send(args.message, args.extension_id)
        print(json.dumps({"reply":reply}))
        return EXT_SEND_EXIT_CODE["completed"]
    except NoRunException:
        return EXT_SEND_EXIT_CODE["did not run"]
    except json.decoder.JSONDecodeError as e:
        logger.error(f"input-error: malformed JSON line: {e}")
        return EXT_SEND_EXIT_CODE["input error"]
    except NoResponseWithinDeadline:
        return EXT_SEND_EXIT_CODE["no response within the deadline"]
    except RuntimeError as e:
        logger.error(f"refused: {e}")
        return EXT_SEND_EXIT_CODE["refused"]
    except ConnectionFailure:
        return EXT_SEND_EXIT_CODE["connection failure"]
    except Exception as e:
        logger.error(f"runtime-error: {e}")
        return EXT_SEND_EXIT_CODE["refused"]

EXT_LIST_EXIT_CODE = EXT_SEND_EXIT_CODE

def ext_list(args) -> int:
    try:
        result = list()
        print(json.dumps({"extensions": result}))
        return EXT_SEND_EXIT_CODE["completed"]
    except Exception as e:
        logger.error(f"runtime-error: {e}")
        return EXT_LIST_EXIT_CODE["other runtime error"]

def ext_reload(args) -> int:
    try:
        
        res = reload(args.extension_id)
        print(json.dumps({"reloaded": res}))
        return EXT_SEND_EXIT_CODE["completed"]
    except NoRunException:
        return EXT_SEND_EXIT_CODE["did not run"]
    except (ConnectionFailure, ConnectionError):
        return EXT_SEND_EXIT_CODE["connection failure"]
    except ConnectionAbortedError:
        return EXT_SEND_EXIT_CODE["connection closed"]
    except InputError:
        return EXT_SEND_EXIT_CODE["input error"]
    except TimeoutError:
        return EXT_SEND_EXIT_CODE["no response within the deadline"]
    except Exception as e:
        logger.error(f"runtime-error: {e}")
        return EXT_SEND_EXIT_CODE["internal error"]

RAW_EXIT_CODE = {
    "completed": 0,
    "did not run": 3,
    "connection failure": 4,
    "connection closed": 5,
    "fences unanswered": 6,
    "input error": 7,
    "other runtime error": 8
}
    

def raw(args) -> int:
    
    if args.port is None:
        logger.info("no --port provided")
        info = get_run_info()
        if info is None:
            logger.error("no-run: .foxctl.port not found; cd to the run directory or pass --port")
            return RAW_EXIT_CODE["did not run"]
        
        pid, port = info
        args.port = port
        logger.info(f"found local instance pid: {pid} at port: {args.port}")
    
    soc = socket.socket()
    try:
        soc.connect(("127.0.0.1", args.port))
    # this except cascade is poorly written, but it does it's job
    except socket.timeout:
        soc.close()
        logger.error(f"connect-failed: 127.0.0.1:{args.port}: connection timed out")
        return RAW_EXIT_CODE["connection failure"]
    except ConnectionRefusedError:
        soc.close()
        logger.error(f"connect-failed: 127.0.0.1:{args.port}: connection refused")
        return RAW_EXIT_CODE["connection failure"]
    except Exception as e:
        soc.close()
        logger.error(f"connect-failed: 127.0.0.1:{args.port}: other error: {e}")
        return RAW_EXIT_CODE["connection failure"]
    
        
    wake_w, wake_r = socket.socketpair()
    script_finished = threading.Event()
    connection_error = threading.Event()
    sent_fences = Counter()
    system_fences = Counter()
    received_fences = Counter()
    
    t = threading.Thread(target=receive, args=(soc, wake_r, script_finished, connection_error, sent_fences, system_fences, received_fences))
    t.start()
    try:
        for line in stdin:
            sendMsg(soc, line)
            req = json.loads(line)
            if req['to'] not in sent_fences:
                sent_fences[req['to']] += 1 # system fence
            if req['type'] == "requestTypes":
                sent_fences[req['to']] += 1 # user fence
        
        for key in sent_fences.keys():
            system_fences[key] += 1
            sendMsg(soc, f'{{"to": "{key}", "type": "requestTypes"}}')
        script_finished.set()
    except json.decoder.JSONDecodeError as e:
        logger.error(f"input-error: malformed JSON line: {e}")
        return RAW_EXIT_CODE["input error"]
    except Exception as e:
        logger.error(f"runtime-error: {e}")
        return RAW_EXIT_CODE["other runtime error"]
    finally:
        wake_w.send(b'o')
        t.join(args.wait) # --wait timeout
        wake_r.close()
        wake_w.close()

    if connection_error.is_set():
        return RAW_EXIT_CODE["connection closed"]
    
    if len(sent_fences - received_fences) > 0:
        logger.error(f"fences-unanswered: {", ".join((sent_fences - received_fences).keys())}")
        return RAW_EXIT_CODE["fences unanswered"]

    return RAW_EXIT_CODE["completed"]

def main():
    parser = argparse.ArgumentParser()
    command_subparser = parser.add_subparsers(dest='command', required=False)
    parser_raw = command_subparser.add_parser('raw')
    parser_raw.add_argument('--port', type=int, required=False, help="""
        Firefox remote debugging server port, if not provided will try to use port from .foxctl.port
""")
    parser_raw.add_argument('--wait', type=int, required=False, default=5, help="""
        Specifies how long foxctl should wait after receiving EOF (useful when piping input)
""")
    parser_raw.set_defaults(func=raw)
    
    parser_ext = command_subparser.add_parser('ext')
    ext_subparser = parser_ext.add_subparsers()
    parser_ext_send = ext_subparser.add_parser('send', help="""
        Send message to the currently running extension (via webext-run), use `browser.runtime.onMessageExternal` to receive messages in extension.
""")
    parser_ext_send.add_argument("--extension-id", type=str, required=False)
    parser_ext_send.add_argument("message", type=str)
    parser_ext_send.set_defaults(func=ext_send)
    
    parser_ext_list = ext_subparser.add_parser("list", help="""
        Return a JSON list of extension info
""")
    parser_ext_list.set_defaults(func=ext_list)
    
    parser_ext_reload = ext_subparser.add_parser("reload", help="""
        reloads current or specified extension
""")
    parser_ext_reload.add_argument("--extension-id", type=str, required=False)
    parser_ext_reload.set_defaults(func=ext_reload)

    command_subparser.default

    # TODO: add an ability to run scripts (good for testing, for now piping work good enough)    
    
    argcomplete.autocomplete(parser)
    args = parser.parse_args()

    if args.command is None:
        args = parser_raw.parse_args()
        sys.exit(parser_raw(args))
    else:
        sys.exit(args.func(args))

if __name__ == "__main__":
    main()