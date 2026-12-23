---
name: webext
description: Develop, hot-reload and drive Firefox WebExtensions with the webext tool and its foxctl client - launching Firefox against a throwaway profile, reloading the temporary addon on file changes, and querying the running browser (raw remote-debugger requests, extension messaging via runtime.onMessageExternal, reloads). Use when building, testing, iterating on, or debugging a Firefox extension.
---

# webext / foxctl — Firefox WebExtension development interface

## 1. Scope

This document specifies the interface of two programs that operate a single Firefox
instance for WebExtension development:

- `webext` — launches Firefox against a generated profile, installs one or more
  extensions as temporary addons, and reloads them when files in their source trees
  change.
- `foxctl` — issues requests to that running instance: debugger protocol requests,
  extension lifecycle operations, and messages to a target extension.

Both programs operate on one state directory, `.foxctl/`, located in the directory
from which `webext run` was started.

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are to be interpreted as
described in RFC 2119.

Both commands are console scripts of one installed package, `webext`. Implementation
map, inside `webext/`: `webext.py` (entry point), `hot_reload.py` (watch, install,
reload), `run_firefox.py` (launch, profile, lock), `foxctl.py` (client CLI), `ext.py`
(extension operations), `websock.py` (bridge server), `path.py` (layout), `log.py`
(`--log` and log routing), `inbox.py` (run discovery). `project-template/` and
`foxctl-ext/` ship as package data. The launcher resolves the Firefox binary by the
fixed name `firefox`; substitution requires editing that constant.

## 2. Terminology

| term | definition |
|---|---|
| run | one `webext run` invocation and the Firefox instance it controls |
| run directory | the working directory in which `webext run` was invoked; the location of `.foxctl/` |
| profile | the generated Firefox profile, `firefox-hot-reload-profile/` in the run directory |
| bridge | the generated extension `foxctl-ext@local`, installed by every run to carry messages between `foxctl` and the target extension |
| op | a message sent to the target extension; its handler is a `runtime.onMessageExternal` listener |
| ready marker | a log line emitted by the target extension when it is initialized; the only external readiness signal (see §11) |

## 3. Quick start

```bash
webext new my-ext
cd my-ext
webext run >run.out 2>run.err &
```

`webext run` does not return until Firefox exits; it MUST be started as a
background job. Output is available in the run directory:

```bash
tail -f .foxctl/log/latest/browser.log     # extension and page console
tail -f .foxctl/log/latest/run.log         # install, reload, watcher events
```

A successful startup records, in `run.log`:

```
installed temporary addon from: /abs/path/to/my-ext
modified file: /abs/path/to/my-ext/src/background.js
```

## 4. Command reference

### 4.1 `webext`

| invocation | effect |
|---|---|
| `webext run` | run the extension in the current directory |
| `webext run /ABS/A` | run the extension at an absolute path |
| `webext run /ABS/A /ABS/B` | install several extensions into one Firefox instance |
| `webext run --log INFO` | additionally log connections, installs, reloads and watcher events |
| `webext run --log DEBUG` | additionally log received packets; high volume |
| `webext run --preserve-profile` | preserve and reuse the profile instead of discarding it |
| `webext run --window-name NAME` | set the Firefox window class to `NAME` (default `webext-firefox`); for window-manager rules |
| `webext new NAME` | copy `project-template/` to `./NAME` |

### 4.2 `foxctl`

| invocation | effect |
|---|---|
| `foxctl raw` | a REPL for the Firefox remote debugging protocol: reads one JSON request per line on stdin, writes received wire packets to stdout |
| `foxctl ext list` | list the extensions installed by this run (see §8.2) |
| `foxctl ext send [--extension-id ID] MESSAGE` | deliver `MESSAGE` to the target extension via `browser.runtime.onMessageExternal`; print the reply |
| `foxctl ext reload [--extension-id ID]` | reload the target extension from its source directory |

`raw` is the direct protocol interface. It has no knowledge of extensions, reloads
or the bridge, and it is the supported route for any request the verbs above do
not cover (see §10).

## 5. Operational requirements

### 5.1 Paths

Extension paths supplied to `webext run` MUST be absolute, or omitted entirely.

Rationale: the addon controller registers installed extensions keyed by their
resolved absolute path, while lookups use the path string as typed. A relative path
therefore fails with `KeyError: <path>` during installation, before the extension is
loaded.

`cd` into the extension and invoke `webext run` with no path, or pass the absolute
path.

### 5.2 Process lifetime

`webext run` MUST be executed as a background job.

Rationale: it blocks until Firefox exits. A caller that applies a timeout kills the
run mid-lifecycle and may leave Firefox alive.

The run terminates Firefox when the run's parent process dies, via
`PR_SET_PDEATHSIG`; killing the launcher terminates the browser within a few
hundred milliseconds.

### 5.3 Concurrency

One run per run directory. A second `webext run` in the same directory MUST exit 3
rather than start a second browser.

Multiple `foxctl` invocations MAY run concurrently against one run; the bridge
serialises ops.

Rationale: `.foxctl/` is per-directory state and the lock (§6.2) is authoritative.

Parallel independent runs require distinct directories.

### 5.4 Preferences

A `user.js` in the run directory is **not** read. The generated profile's own
`user.js` holds the defaults (remote debugging enabled, connection prompt disabled,
blank start page, console routed to stdout) and is regenerated on every run that
does not preserve the profile.

To set preferences:

1. start a run with `--preserve-profile`, which keeps the profile and leaves its
   `user.js` untouched;
2. stop the run, edit `firefox-hot-reload-profile/user.js` in the run directory;
3. start every subsequent run for that extension with `--preserve-profile`.

Rationale for the caveat: without the flag the profile directory is deleted at the
start of each run, so edits to it cannot survive. There is no interface for
supplying additional prefs besides the profile file.

### 5.5 Reload triggering

A reload is triggered by a file-close event anywhere in a watched extension tree.

- An editor that writes a temporary file and renames it still triggers a reload.
- A change that does not close a file inside the tree (for example a rename
  performed from outside it) does not trigger a reload.
- `.foxctl/` and the profile directory are excluded by absolute prefix, so log
  writes and bridge generation MUST NOT cause reloads.

Reloads are whole-extension. There is no partial or per-module reload.

### 5.6 Observation channel

The run's stdout is not an observation channel. Callers MUST observe state through
`.foxctl/log/`.

Rationale: the browser's stdout is tee'd to both `browser.log` and the terminal,
but only the file persists and only the file is complete. A test MUST NOT parse the
run's stdout.

### 5.7 Cleanup

The profile directory is removed at the end of a normal run unless
`--preserve-profile` was given.

A run that is killed leaves the profile directory and its last log directory in
place. Removal is guaranteed at the next invocation of `webext run` in the same
directory, not at the time of failure.

### 5.8 Window class and focus

`webext run --window-name NAME` sets the window class of the Firefox window by
passing `--name NAME` and `--class NAME` to the browser. The default is
`webext-firefox`.

The window class is the hook for window-manager rules: place the window on a
dedicated workspace or monitor, prevent focus stealing, or exclude it from task
switching. `webext` does not implement focus policy itself. Firefox's
`--foreground` is not a recognised flag and has no effect on focus, so focus
behaviour MUST be configured in the window manager, matched by this class name.

Example: on KDE Plasma, start the run with `--window-name webext-agent` and add
window rules matching `webext-agent` to place the window on a specific virtual
desktop and screen and to prevent focus stealing. A human can then use the
computer alongside an agent owning that window.

## 6. State and layout

### 6.1 Layout

```
<run directory>/
├── firefox-hot-reload-profile/
│   └── user.js
└── .foxctl/
    ├── log/
    │   ├── latest -> <run-id>
    │   └── <run-id>/
    │       ├── run.log
    │       ├── browser.log
    │       └── rdp.log
    ├── foxctl-ext/
    │   ├── manifest.json
    │   ├── background.js
    │   └── config.json
    ├── run.json
    └── run.lock
```

`<run-id>` has the form `YYYYMMDD-HHMMSS-<4 hex digits>`.

`.foxctl/foxctl-ext/` is regenerated on each run: `manifest.json` and
`background.js` are copied from `foxctl-ext/` in the implementation directory, and
`config.json` is written by the run (§8.6).

### 6.2 Lock and record

`.foxctl/run.lock` is authoritative for "a run is active". It is held with an
exclusive advisory lock for the lifetime of the run, and the lock file is never
unlinked.

`.foxctl/run.json` is advisory. It records `pid`, `port` and `id`, is written only
after the debugger port accepts connections, and is removed on exit.

Constraints:

- A held lock with no record indicates a run that is starting or exiting. Clients
  MUST report exit 3 in this state rather than fail.
- The recorded `pid` MUST NOT be used as a liveness test. Liveness is the lock.
- A process that finds an active run in the run directory MAY join its run id; two
  shells in one directory share one run and one log directory.

### 6.3 Logs

| file | contents |
|---|---|
| `run.log` | logging emitted by the implementation: installs, reloads, watcher events |
| `browser.log` | the browser's stdout: extension console, page console, JavaScript errors |
| `rdp.log` | debugger protocol traffic |

- Log files are written at DEBUG unconditionally. `--log` sets the console level
  only.
- Third-party logging (`watchdog`) is capped at WARNING so that a DEBUG run does not
  emit unbounded watcher output.
- Log directories are retained to a maximum of 10; the oldest are pruned at the
  next run.
- `latest` is a symlink to the current run's log directory, replaced at each run.

## 7. Exit codes

Both programs use one vocabulary.

| code | meaning |
|---|---|
| 0 | the request was carried out |
| 2 | command line rejected by the argument parser |
| 3 | no run in this directory, or another run is active |
| 4 | the run exists but cannot be reached; for `webext run`, the browser did not come up |
| 5 | the connection was closed during the operation |
| 6 | no response within the deadline |
| 7 | input rejected: invalid extension, path without `manifest.json`, malformed request, unknown addon id where the verb resolves one |
| 8 | internal error: the run's own state (bridge, configuration) is not usable |
| 9 | the browser or the extension refused the operation |

Codes 0 and 2 are distinct categories; codes 3 through 9 identify distinct failure
modes that a caller is expected to handle differently — retry, wait, correct the
input, or report — and MUST NOT be collapsed into a generic non-zero. `webext run`
additionally translates signal death to 128 + signal number.

## 8. Extension bridge

### 8.1 Requirement on the target extension

An extension is reachable if and only if it registers a
`browser.runtime.onMessageExternal` listener:

```js
browser.runtime.onMessageExternal.addListener((message, sender) => {
  if (message === "state") return Promise.resolve({ready: true});
  // return a value to reply, or return nothing
});
```

`externally_connectable` MUST NOT be declared. It is not a Firefox manifest
property; declaring it produces
`Warning processing externally_connectable: An unexpected property was found` and
has no effect. Firefox does not apply an extension id allow-list to
extension-to-extension messaging.

### 8.2 Operations

`ext list` reports the extensions installed by this run, one entry each, sorted by
`id`. The bridge is excluded. Entry fields:

| field | source |
|---|---|
| `id`, `name` | addon descriptor |
| `path` | the extension's source directory as a filesystem path, trailing separator retained |
| `temporary`, `persistent_background`, `warnings` | addon descriptor |
| `version`, `manifest_version` | `<path>/manifest.json`, `null` when the file is unreadable |

`ext send` delivers one message and reports the reply:

- The command blocks until the reply is available.
- stdout is a single JSON object, `{"reply": <value>}`, for every reply type. A
  listener that returns nothing yields `{"reply": null}`.
- Exit 0 indicates the request was carried out, including when the extension's
  reply is itself an error description.

`ext reload` re-reads the extension from its source directory. It reports
`{"reloaded": ["<id>"]}` on success.

An exit of 0 from `ext reload` indicates acceptance by the browser, not completion:
the background script restarts asynchronously. Callers requiring the new code to be
live MUST wait for the extension's ready marker (§11).

### 8.3 Timing

Fixed deadlines, not parameters:

| stage | deadline |
|---|---|
| extension answers an op | 10 s |
| client abandons the response | 15 s |

An op with no answer within 10 s produces exit 6. A listener that returns a promise
which never settles is therefore observed as a deadline, not as a refusal.

### 8.4 Failure mapping

| condition | code |
|---|---|
| no run in the run directory | 3 |
| bridge or its configuration unusable | 8 |
| no answer within the deadline | 6 |
| no extension answers the id, or nothing is listening, or the listener threw | 9 |

The message accompanying exit 9 names the target id.

### 8.5 Scope

The bridge forwards one message and returns one value. It does not provide:

- access to the extension's storage, DOM or module state;
- evaluation of arbitrary JavaScript in the extension's context;
- per-extension attribution of console output;
- delivery to an extension that does not register `onMessageExternal`.

Any further capability MUST be implemented by the extension as an op.

Rationale: Firefox exposes no mechanism to attach to another extension's context.
The addon descriptor answers `requestTypes` with `reload`,
`terminateBackgroundScript`, `reloadDescriptor` and `getWatcher`; `getTarget` on it
returns `unrecognizedPacketType`, `getWatcher` never answers, extension pages are
absent from `Services.wm` enumeration, and `extension.getBackgroundPage()` does not
exist.

The console stream carries no extension attribution, so `ext list` cannot report
liveness and `foxctl` cannot report per-extension logs.

### 8.6 Wire protocol

Maintainer-facing; the interface above is the contract.

The bridge is a WebSocket client. It connects to `ws://<ip>:<port>` from
`config.json`, sends the role string `foxctl-ext`, then exchanges:

| direction | payload |
|---|---|
| server → bridge | `{"type": "ext_send", "extensionId": "<id>", "message": <value>}` |
| bridge → server | `{"type": "completed", "reply": <value>}` |
| bridge → server | `{"type": "error", "code": 6 \| 9, "error": "<message>"}` |

One op is in flight at a time; requests are serialised by the server.

## 9. Python API

`ext.py` exposes the same operations to a Python caller:

```python
from ext import send, list, reload

send("state")                     # -> the reply, natively typed
send("state", "vx@test.local")    # explicit target
list()                            # -> list of entry dicts, as in §8.2
reload("vx@test.local")
```

- `send` returns the reply value itself (`dict`, `str`, `int`, `None`). It does not
  return JSON text and does not require parsing.
- Failures raise the typed exceptions in `exception.py`, each carrying
  `error_code`: `NoRunException` 3, `ConnectionFailure` 4, `ConnectionClosed` 5,
  `NoResponseWithinDeadline` 6, `InputError` 7. A refusal (9) raises
  `RuntimeError` with the browser's message.
- The run is resolved from the process working directory at import time. A caller
  MUST run from the run directory.
- Deadlines are the fixed values in §8.3.

## 10. Direct protocol access

`foxctl raw` reads one JSON request per line and writes the wire packets received.
The framing is `<byte-length>:<json>`, with the length in bytes; replies interleave
with asynchronous packets, so a request's answer is identified by its `from` field.

```bash
echo '{"to":"root","type":"getRoot"}' | foxctl raw
```

A higher-level client for interactive use ships in the development checkout as
`scripts/rdp.py` — it is not part of the installed package. Its verbs are `tabs`,
`eval`, `chrome`, `pref`, `addons`, `nav`, `shot`, `rules`, `frames`, `processes`,
`title`, `firstlink`, `type`, `setpw`. It takes an explicit `--port`; the port is
recorded in `.foxctl/run.json`.

Constraints on this interface:

- `evaluateJSAsync` does not await promises. A promise result is returned as an
  object grip; capture it explicitly and poll:
  `p.then(r => { window.R = r; }, e => { window.E = String(e); }); 'sent'`, then
  read `window.R`.
- Extension pages forbid inline scripts (content security policy). A page-side hook
  requires an external `.js` file.
- No synthetic browser input exists: no actor accepts a key or a click. Page user
  interface MAY be driven by dispatching DOM events (`mousedown`, `mouseup`,
  `click` with coordinates) from page script; browser chrome cannot be driven, and
  widgets that require `isTrusted` do not respond.
- `getCachedMessages` is not a history. A new client observes an empty cache; live
  output is obtained by `startListeners` on the frame's `consoleActor`.

## 11. Testing guidance

Non-normative, but the properties in §5 constrain the approach.

- Readiness MUST be determined by an explicit log marker from the extension,
  matched against `.foxctl/log/<run-id>/browser.log`. Sleeps are not a substitute.
- Assertions SHOULD be made on effects visible to the page (navigation, DOM
  inspection via `eval`) rather than on extension internals, which are not
  observable (§8.5).
- An extension's own unit tests SHOULD be exposed as an op that runs them and
  reports a summary through the reply or the console.
- Each test SHOULD use a distinct directory; cleanup occurs on the next run in that
  directory (§5.7).
- For assertions on extension internals — messaging round trips, storage, event
  ordering, lifecycle callbacks — this interface is insufficient. Mozilla's
  `ExtensionTestUtils` harness provides `loadExtension`, `awaitStartup`,
  `awaitMessage` and `unload`, and requires a mozilla-central build. Linting,
  packaging and signing are outside this document's scope; `addons-linter` and
  `web-ext` cover them.

The properties in §5 through §8 are covered by the suites in
`.live-test/verify/` (`test_foxctl_raw.py`, `test_foxctl_rendezvous.py`,
`test_webext_run.py`, `test_logging.py`, `test_ext.py`; the rendezvous suite accepts
`--slow` for the two real-lifecycle cases).

## 12. Troubleshooting

| symptom | cause |
|---|---|
| `connection refused` repeated indefinitely | Firefox did not open the debugger port. Verify the `firefox` binary, that a window opened, and that the profile `user.js` exists. Retry with `--log DEBUG`. |
| `no manifest.json found in <cwd>` (exit 7) | The run directory is not an extension. |
| exit 3, another run active | A previous run in this directory holds `.foxctl/run.lock`. |
| addon install rejected (exit 7) | Manifest invalid. Check `name`, `version`, `manifest_version`, and supply a stable `browser_specific_settings.gecko.id`. |
| no reload after a save | The change did not close a file inside a watched tree, or a relative path was passed (§5.1). |
| `KeyError` during install or reload | A relative path was passed (§5.1). |
| `OSError: Read-only file system`, then a connect loop | The run directory is not writable, so the profile cannot be created. |
| large volumes of `dconf-CRITICAL` / `nsSigHandlers` on stderr | Firefox cannot write `$XDG_RUNTIME_DIR`. Cosmetic under a sandbox. |
| extension loaded, no console output | Check `run.log` for the install line; `browser.log` receives the browser's stdout, which is routed by `devtools.console.stdout.content`, set by the generated profile. |
| prefs from a `user.js` in the run directory have no effect | That file is not read (§5.4). Use `--preserve-profile` and edit the profile's own `user.js`. |
| Firefox steals focus and opens on the currently focused screen | Window placement and focus are the window manager's. Start the run with `--window-name NAME` and add a rule matching that class to place the window on a dedicated desktop/screen and prevent focus stealing (§5.8). |
| `ext send` exits 9 | Nothing is listening on that id, or the id is wrong. The message names the id (§8.4). |
| `ext send` exits 6 | No answer within 10 s; a listener is awaiting something that never settles. |
| `ext list` empty | No temporary extension was installed, or the command ran in a different directory. |

## 13. Known limits

1. One Firefox instance per run directory; parallelism requires separate directories.
2. No access to another extension's internals; this is a platform property (§8.5).
3. No synthetic input at the browser level (§10).
4. Reloads are whole-extension only (§5.5).
5. Extension console output carries no per-extension attribution (§8.5).
