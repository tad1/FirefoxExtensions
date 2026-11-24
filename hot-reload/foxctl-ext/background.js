console.log("hello world!")


/** @type {WebSocket} */
let socket = null;

function connect(ip, port){
    socket = new WebSocket(`ws://${ip}:${port}`)
    socket.onopen = () => {
        console.log("opened")
        socket.send("Hello Server!")

    }

    socket.onmessage = (e) =>{
        console.log("received messeage:", e.data)
    }
}

connect("127.0.0.1", 8765)