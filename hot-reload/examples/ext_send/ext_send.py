from webext.ext import send
import json

res = send(json.dumps({"type":"add", "a":"mao", "b":"mao"}))
print(res)