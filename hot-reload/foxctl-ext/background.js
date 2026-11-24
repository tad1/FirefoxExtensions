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
}

async function pong(request){
    socket.send("pong")
} 

async function extSend(request){
    let extensionId = request['extensionId'];
    let messeage = request['message'];
    let res = await browser.runtime.sendMessage(extensionId, messeage);
    socket.send("finished")
}
connect(data['ip'], data['port'])
