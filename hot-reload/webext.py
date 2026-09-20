#!/usr/bin/env python
import argparse, argcomplete
import json
import logging
import os
import shutil
import socket

import hot_reload

def handle_new(args):
    dst = os.path.join(os.getcwd(), args.name)
    src = os.path.join(os.path.dirname(os.path.realpath(__file__)), "project-template")
    shutil.copytree(src, dst, dirs_exist_ok=True)

def handle_run(args):
    log_numeric_level = getattr(logging, args.log)
    logging.basicConfig(level=log_numeric_level)
    hot_reload.main(paths=args.path, clear=(not args.n))


def sendMsg(socket: socket.socket, req: str):
    
    msg = f"{len(req.encode())}:" + req
    socket.send(msg.encode())

def rcvMsg(socket: socket.socket):
    resp = ''
    num_buffer = bytearray()
    MAX_NUM_BUFF_SIZE = 10
    try:
        char = socket.recv(1)[0]
        n_char = 0
        while char != ord(':'):
            num_buffer.append(char)
            char = socket.recv(1)[0]
            n_char += 1
            if(n_char >= MAX_NUM_BUFF_SIZE):
                raise "[rcvMsg]: bad input"
        
        expected_bytes = int(num_buffer.decode())

        resp = socket.recv(expected_bytes)
        resp = resp.decode()
        
    finally:
        return resp

def handle_send(args):
    soc = socket.socket()
    soc.connect(("127.0.0.1", args.port))
    sendMsg(soc, args.messeage)
    n = args.n
    
    # AI Generated    
    for I in range(n):
        print(rcvMsg(soc))
    


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    command_subparser = parser.add_subparsers(dest='command', required=False)
    parser_run = command_subparser.add_parser('run')
    parser_new = command_subparser.add_parser('new')
    parser_send = command_subparser.add_parser('send')
    command_subparser.default

    parser_run.add_argument('path', type=str, nargs="*", default=[os.getcwd()])
    parser_run.add_argument('--log', type=str, required=False, default="WARNING", choices=["DEBUG", "INFO", "WARNING", "WARN", "ERROR", "CRITICAL"])
    parser_run.add_argument('-n', action='store_true')
    parser_run.set_defaults(func=handle_run)
    

    parser_new.add_argument('name', type=str)
    parser_new.set_defaults(func=handle_new)
    
    parser_send.add_argument('port', type=int)
    parser_send.add_argument('messeage', type=str)
    parser_send.add_argument('-n', required=False, type=int, default=1)
    parser_send.set_defaults(func=handle_send)
    
    argcomplete.autocomplete(parser)
    args = parser.parse_args()

    if args.command is None:
        args = parser_run.parse_args()
        handle_run(args)
    else:
        args.func(args)