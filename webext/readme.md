# webext

A python package I use for Firefox extension development.  Comes with CLI tools (`webext` and `foxctl`) and Python API.

> Note, this package is intended for my personal use.  It's a non-public release, if you want improvement then open issue: "improve API".

## How it works:
`webext new <myextension>` to create a new extension with LSP support <small style="opacity:0.7">(open issue if not working on your IDE)</small>.
You will get:

```
myextension
├── jsconfig.json
└── manifest.json
```

`webext run` launches a customized Firefox for development: it hot-reloads extension, supports debugging tools, and allows sending messages to your extension.  Allows launching more than one temporary addon.

`webext run` creates a temporary extension `foxctl-ext` and an additional context `myextension/.foxctl` for Python scripts and `foxctl` tool.

`foxctl` allows you to interact with browser.  This is what it can do:
- `foxctl raw` is REPL for Firefox RDP ([Remote Debugging Protocol](https://firefox-source-docs.mozilla.org/devtools/backend/protocol.html)).
- `foxctl ext send <MESSAGE>` sends message to extension (see [example](https://github.com/tad1/FirefoxExtensions/tree/master/hot-reload/examples/ext_send)).
- `foxctl ext reload` explicitly reloads extension.
- `foxctl ext list` return JSON info about installed temporary addons



## Limitations

- tested only on Firefox 156
- `webext run <PATH>` requires absolute paths
- no support for custom `user.js` you either need to edit code, or use `--preserve-profile`
- not good enough API


## Install

1. clone the repository:

```sh
git clone https://github.com/tad1/FirefoxExtensions
cd FirefoxExtensions/webext
```

2. install as a package:

- Arch linux: `makepkg -si`
- Debian: `makedeb -si`
- Python: `pip install .`
- Python (editable): `pip install -e .`

## Additional stuff

### Window rules

`webext run` takes a `--window-name` argument; this is useful for creating a workflow.  

Example: on KDE Plasma I set window rules for `webext-agent` to run firefox on a specific virtual desktop on a specific screen without sealing focus.  This allows me to use computer alongside with LLM agent.


## AI Usage

Everything except `SKILL.md` is handmade.  In this project I've explored the reversed roles. And I enjoyed it.
> me: "Ok, we are going to make redesign of webext and firefox interface for agents.  And from now the user - agent roles are reversed.  I'm the agent you are the user."

The goal for DeepSeek was to make `SKILL.md` for extension development and demand functionalities that would be useful for agents.  DeepSeek was a client, I was a developer. <small style="opacity:0.7">There's more to that, but I'm unable to summarize it in two sentences.</small>  So, yes I basically enslaved myself to AI.
