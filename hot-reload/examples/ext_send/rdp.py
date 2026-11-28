from webext.rdp_com import sendMsg, rcvMsg
from webext.foxctl import get_run_info
from socket import socket
import json

_,port = get_run_info()
soc = socket()
soc.connect(("127.0.0.1", port))

# on start you always receive a greeting message
greeting = rcvMsg(soc)
print("greeting:",greeting)

def send(dict: dict) -> dict:
    sendMsg(soc, json.dumps(dict))
    return json.loads(rcvMsg(soc))

# note, we have a separate function for sending and receiving.
# Firefox uses both request/reply and request/reply/notify communication pattern
#   in the same communication channel.
# however in my next API version it will separate and simplify use

# there's no good reference or documentation for RDP requests
# the best way I've found is to send request:
#    {"to": <actor-id>, "type": "requestTypes"}
#    this returns list of all possible request to a specyfic actor
# then ask LLM how to send a specyfic request

root = send({"to": "root", "type": "getRoot"})
screenshoot_actor_id = root["screenshotActor"]

tab = send({"to":"root", "type":"getTab"})
res = send({"to":tab['tab']['actor'], "type":"navigateTo", "url":"https://example.com", "waitForLoad": True})
