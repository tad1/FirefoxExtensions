// content script, that implement picker overlay for XML docs

/**
 * @type {Array<HTMLElement>}
 */
let selectedNodes = []
let context = document.body;

/**
 * @type {HTMLElement}
 * */ 
// Adding an additional container allow to set the `relative` target
const pickerContainer = document.createElement("div");
pickerContainer.style.cssText = `
    display: contents;
    inset: 0;
    pointer-events: none;
    z-index: 2147483647;
`
const pickVisual = document.createElement("div");
pickVisual.style.cssText = `
    position: absolute;
    background-color: hsl(197, 71%, 73%);
    opacity: 0.6;
    z-index: 2147483647;
`
const horizontalLine = document.createElement("div");
horizontalLine.style.cssText = `
    position: absolute;
    width: 100%;
    left: 0;
    outline: 1px dashed hsl(200, 100%, 40%);
    z-index: 2147483647;
`;
const verticalLine = document.createElement("div");
verticalLine.style.cssText = `
    position: absolute;
    height: 100%;
    top: 0;
    outline: 1px dashed hsl(200, 100%, 40%);
    z-index: 2147483647;
`;
pickerContainer.appendChild(pickVisual);
pickerContainer.appendChild(horizontalLine);
pickerContainer.appendChild(verticalLine);

// This shouldn't affect website
// document.body.style.position = "relative";

const handleMove = (e)=>{
    const element = e.target;
    if(hovered_element !== element){
        element.classList?.add("__node_picked");
        const rect = element.getBoundingClientRect();
        const offsetTop = rect.top + window.scrollY;
        const offsetLeft = rect.left + window.scrollX;
        pickVisual.style.top = offsetTop + "px";
        pickVisual.style.left = offsetLeft + "px";
        pickVisual.style.width = rect.width + "px";
        pickVisual.style.height = rect.height + "px";
        horizontalLine.style.top = offsetTop + "px";
        horizontalLine.style.left = window.scrollX + "px";
        horizontalLine.style.height = rect.height + "px";
        verticalLine.style.top = window.scrollY + "px";
        verticalLine.style.left = offsetLeft + "px";
        verticalLine.style.width = rect.width + "px";
    }
}

var hovered_element = document.createElement("u")
/**
 * 
 * @param {MouseEvent} e 
 */
const handleClick = (e)=>{
    // handle select
    e.preventDefault();
    e.stopPropagation();
    document.removeEventListener('pointermove', handleMove);
    document.removeEventListener('click', handleClick);

    selectedNodes.push(e.target);
    pickerContainer.remove();
    e.target.classList.toggle("__node_selected")
    hovered_element.classList.remove("__node_picked")
    browser.runtime.sendMessage({type: "picked"})
}

const handlePickerStart = ()=>{
    document.addEventListener('pointermove', handleMove)
    document.addEventListener('click', handleClick)
    document.body.appendChild(pickerContainer);
}

const predict = ()=>{
    //  parameters:
    // element type, className
    // hierarhy list (w, w/o position)
    // 
    /** @type {Set<string>[]} */
    let sets = selectedNodes.map(v => new Set(v.classList));
    let hierarhy = selectedNodes.map(node => {
        let currentElement = node;
        let res = [currentElement.tagName]
        while(currentElement.parentElement !== null){
            currentElement = currentElement.parentElement;
            res.push(currentElement.tagName);
        }
        return res.reverse()
    });
    const zip = (...arr) => Array(Math.max(...arr.map(a => a.length))).fill().map((_,i) => arr.map(a => a[i]));  
    let zip_hierarhy = zip(...hierarhy)
    let common_hierarhy = []
    for (let idx = 0; idx < zip_hierarhy.length; idx++) {
        const element = zip_hierarhy[idx];
        console.log(element)
        if(!element.every(v => v === element[0])){
            break;
        }
        common_hierarhy.push(element[0])
    }
    let commonClasses = sets.reduce((a,c) => a.intersection(c));
    console.log(commonClasses)
    console.log(common_hierarhy)
    let xpath = "/"+common_hierarhy.reduce((a,c) => a + "/" + c)
    console.log(xpath)
    let iterator = document.evaluate(xpath, document)
    
    const predicted = [];
    let thisNode = iterator.iterateNext();

    while (thisNode) {
        console.log(thisNode);
        predicted.push(thisNode);
        thisNode = iterator.iterateNext();
    }
    predicted.forEach(node =>{
        node.classList.add("__node_predicted")
    })
    document.querySelectorAll()


}

browser.runtime.onMessage.addListener((data, sender)=>{
    console.log(data)
    if(data.command === "pick"){
        console.log("start pick!")
        handlePickerStart();
    }
    if(data.command === "predict"){
        predict();
    }
})


handlePickerStart()
