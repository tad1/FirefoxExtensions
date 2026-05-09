console.log('test!')

browser.runtime.onMessage.addListener((message, _)=>{
    if(message.command === "pass-to-tab"){
        browser.tabs.sendMessage(message.tabId, message.message);
    }
})
