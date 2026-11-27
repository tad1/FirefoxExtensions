import data from './config.json' with {type: 'json'}
// note protocol coupling, 
/** @type {Map<String, Function<object>>} */
const dispatchMap = new Map([
    ["ext_send", extSend],
    ["ping", pong]
]);

/** @type {WebSocket} */
let socket = null;

function connect(ip, port){
    socket = new WebSocket(`ws://${ip}:${port}`)
    
    socket.onopen = (e) => {
        // note coupling; we need to specify the role of client
        socket.send("foxctl-ext")
    }

    socket.onmessage = async (e) =>{
        let request;
        try{
            request = JSON.parse(e.data)
        } catch(err){
            console.warn("Received non-JSON payload:", e.data)
            return
        }
        let type = request['type'];
        let fn = dispatchMap.get(type)
        await fn(request)
    }

    socket.onclose = (e) =>{
        console.log("connection closed ",e.reason)
    }
}

async function pong(request){
    socket.send("pong")
} 

const Result = Object.freeze({
    COMPLETED: "completed",
    ERROR: "error",
})

async function extSend(request){
    let extensionId = request['extensionId'] || data['extensionId'];
    let messeage = request['message'];
    try {
        let res = await browser.runtime.sendMessage(extensionId, messeage);
        // note, if `res` is undefined then `reply` field is ommited in serialized JSON
        socket.send(JSON.stringify({"type":Result.COMPLETED, "reply":res}))
    } catch (error) {
        console.error(error)
        socket.send(JSON.stringify({"type": Result.ERROR, "error": `${extensionId}: ${error.toString()}`}))
    }
}
connect(data['ip'], data['port'])
