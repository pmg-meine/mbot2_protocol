# mBot2 application protocol 0.1.0

A web client controls one mBot2 through a native bridge. The same JSON-RPC
messages work in a local web view and through a classroom or home broker.
This repository specifies the application interface above the original
CyberPi firmware. It contains no transport code or device drivers.

Start with the [local handshake](examples/scenarios/local.json) or follow
[computer-initiated pairing](examples/scenarios/pairing.json) through the
first robot status query. Each trace includes the actual wire messages.

| Implementing | Read |
| --- | --- |
| Any participant | [Architecture](spec/architecture.md), [wire profile](spec/overview.md), [lifecycle](spec/lifecycle.md), [errors](spec/errors.md) |
| Client and bridge | [Negotiation](spec/bridge.md), [discovery and connection](spec/robot.md), [upload](spec/program.md), [console](spec/console.md) |
| Remote participant | [Sessions and routing](spec/broker.md), [QR and manual pairing](spec/pairing.md) |
| Release integration | [Compatibility and model generation](spec/versioning.md), [changelog](CHANGELOG.md) |

## Use the bundle

Pin the reviewed release commit for `v0.1.0` when tagged. Keep the entire
[schemas directory](schemas/) together and register each document by its
absolute `$id` locally. No schema download is required. Validate a message
against [message.json](schemas/message.json), then check the exact response
type using the outstanding request as described in the [profile](spec/overview.md).
Use [pairing-v1.json](schemas/broker/pairing-v1.json) separately for QR data.
Use the [fixtures](examples/) directly in any language.

## Verify locally

With Python 3.11 or newer, from this directory run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

After dependency installation the checks run offline. They inspect every
schema and reference, replay the examples, reject negative cases and check
local documentation links and API coverage. No broker, simulator or robot
is needed. These are contract tests. Timing, permission dialogs, DNS,
certificate handling and actual execution evidence need integration tests
in the consuming projects.
