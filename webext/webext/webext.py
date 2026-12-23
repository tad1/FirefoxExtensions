#!/usr/bin/env python
import argparse, argcomplete
import os
import sys
import shutil
from .run_firefox import set_pdeathsig
from .path import CWD, PROJECT_TEMPLATE_DIRECTORY
from .log import setConsoleLevel, setFileHandlers
from .defaults import WINDOW_NAME
import logging

from . import hot_reload

def handle_new(args):
    dst = CWD / args.name
    src = PROJECT_TEMPLATE_DIRECTORY
    shutil.copytree(src, dst, dirs_exist_ok=True)

def handle_run(args):
    set_pdeathsig()
    log_numeric_level = logging.getLevelNamesMapping()[args.log]
    setFileHandlers()
    setConsoleLevel(log_numeric_level)
    return hot_reload.main(paths=args.path, clear=(not args.preserve_profile), window_name = args.window_name)

def main():
    parser = argparse.ArgumentParser()
    
    command_subparser = parser.add_subparsers(dest='command', required=False)
    parser_run = command_subparser.add_parser('run')
    parser_new = command_subparser.add_parser('new')
    command_subparser.default

    parser_run.add_argument('path', type=str, nargs="*", default=[os.getcwd()])
    parser_run.add_argument('--log', type=str, required=False, default="WARNING", choices=["DEBUG", "INFO", "WARNING", "WARN", "ERROR", "CRITICAL"])
    parser_run.add_argument('--window-name', type=str, required=False, default=WINDOW_NAME, help="Set firefox window class, useful for setting custom window rules.  Defaults to 'webext-firefox'.")
    parser_run.add_argument('--preserve-profile', action='store_true', help="When set: preserve and reuse existing firefox profile; default behavior is: to remove profile - best effort clean at the end of run, and guaranteed clean with new run.")
    parser_run.set_defaults(func=handle_run)
    

    parser_new.add_argument('name', type=str)
    parser_new.set_defaults(func=handle_new)
    

    argcomplete.autocomplete(parser)
    args = parser.parse_args()

    if args.command is None:
        args = parser_run.parse_args()
        sys.exit(handle_run(args))
    else:
        sys.exit(args.func(args))
        

if __name__ == "__main__":
    main()