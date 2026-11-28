browser.runtime.onMessageExternal.addListener((msg, sender, sendResponse)=>{
    // try `foxctl ext send "ping"`
    if(msg == "ping"){
        sendResponse("pong")
        return;
    }
    // try `python ext_send.py`
    const obj = JSON.parse(msg)
    if(obj["type"] == "add"){
        sendResponse(obj["a"] + obj["b"])
        return;
    }
})

