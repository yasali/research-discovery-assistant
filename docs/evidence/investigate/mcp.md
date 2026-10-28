# Private stdio MCP checkpoint — 28 October 2026

T008 is implemented and verified. The same five frozen research services now work through direct
Python, typed LangChain objects and a separately running, negotiated MCP server. This is software
and protocol evidence, not native model capability, research quality or human learning acceptance.
Single-agent mode remains unavailable until its separate counter/capability/runtime tasks pass.

## Dependency and installed-source review

Pinned `mcp==2.3.0` resolves with all 74 previous locked package versions retained. Fourteen packages
were added to the lock, including Windows-only `pywin32`; thirteen were installed on macOS. The
exact graph, source fingerprints and verification counts are in [mcp.json](mcp.json). Runtime lock
SHA-256: `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.
Python 3.12.14, uv 0.12.5, Spec Kit 1.1.3 and selected source/model assets are unchanged.

The current package and tagged server were checked against [official package metadata](https://pypi.org/project/mcp/2.3.0/)
and [tagged server source](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/lowlevel/server.py).
Installed client/session, client/stdio, server/stdio, server/runner and telemetry sources were then
inspected. Important actual behavior:

- High-level client calls can continue/relist. Even low-level `call_tool` may refresh tool schemas
  while validating a result. Use one `ClientSession.send_request` per operation after one explicit
  initialize and one tool discovery. Do not use automatic modern negotiation or a retry driver.
- SDK stdio readers buffer lines without an application byte ceiling. A small bounded pipe adapter
  feeds the real SDK session/server instead. It uses actual JSON-RPC over OS pipes, not direct calls.
- The server includes OTel middleware by default. Clear it explicitly. Publish only tool capabilities
  and no extensions; the SDK may serialize an empty extension map, which grants no capability.
- Typed SDK models may drop unknown fields; revision parsing can differ from raw protocol input.
  The server checks raw context fields before admission. Tests use generic raw requests so ownership
  and continuation fields actually reach the server rather than disappearing in the client model.

## Execution and authority

`private_mcp(service)` explicitly starts the current installed Python in isolated mode with no HTTP
listener, fresh minimal environment and no provisioning command. Root/owner/corpus/data directory
are host startup bindings. Imports, server construction and context construction start no process,
create no data and perform no model/source IO. Shared descriptions now live with the common schemas;
the framework and MCP adapters consume the same constants. The existing synthetic fixture was moved
unchanged into root test support so both contract and subprocess checks reuse it.

Every actual server tool execution enters `ResearchTools.execute` under the original journal,
deadline and ceilings. The client adds no reservation. Protocol IDs, metadata, task augmentation,
continuations, sampling, roots and elicitation cannot grant authority. Unknown tools and invalid
arguments retain common normalized outcomes. Frozen fetch returns verified stored access or
unavailable. Exact returned passage text/hash/locator/provenance match the direct service.

The pipe limits each frame before parsing to 1 MiB, each direction to 64 messages and inbound server
control traffic to eight messages. The service separately retains its 64 KiB arguments, 256 KiB
results and original tool timeout. Initialization/discovery are bounded to ten seconds; the server
life ends by the original root deadline. Pipe writes handle short writes. Client validation accepts
only the expected output schema and matching text/structured JSON; schema references are local.
Unsolicited server callbacks and claimed/inconsistent results fail closed without continuation.

Cancellation or transport failure marks the connection failed, closes the owned child and prevents
another call on that connection. No uncertain operation is resent. Bounded close/terminate/kill
targets only that child. A cancelled spawn retains ownership of a late-created process and reaps it.
Server reservations survive response loss in the original journal; reconnecting initializes and
discovers without replaying research work. Durable agent replay fences remain T015's separate task.

## Agent-run evidence

New module tests first failed on missing implementation. Startup-cancellation and initialization
timeout cases later failed before their cleanup corrections. Final checks:

- **22 MCP tests pass**, including ten real direct/framework/protocol parity cases, raw unsupported
  fields, actual shared last-unit races, cancellation, response loss/reconnect, malformed/oversized
  server frames, control/message floods, callback denial and short writes.
- **324 Python tests pass**, one actual-model test deselected. Locked Ruff lint/format, strict mypy
  (38 modules), JavaScript syntax, three isolated rendering tests and `git diff --check` pass.
- A new isolated environment installed the exact hash-locked runtime and rebuilt wheel. Passive
  doctor/empty UI/packaged lock/profile and explicit temporary migration checks pass. Server factory
  construction passed with network and subprocess creation denied.
- An installed-wheel real subprocess round trip passed on a synthetic frozen corpus using protocol
  **2025-11-25**. Its only messages were `initialize`, `notifications/initialized`, `tools/list` and
  one `tools/call`. Direct plus MCP consumed **two tool attempts, zero model calls/tokens and zero
  unresolved usage**. The child exited on close. Parent network connection attempts were denied;
  acquisition fixture responses were explicitly mocked. This does not claim modern-era negotiation.
- All **15 historical bundles** and **127 review-packet file hashes** still verify. The original
  development summary SHA-256 is unchanged:
  `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`.

No new inference, public-source request, source label, review judgement or learner answer was
generated. Browser, container rebuild and remote CI were not run; no UI changed. Human learning,
scientific/source acceptance and release gates remain open. Next dependency: T009's distinct
full-history/tool counter, then T010's ten actual native-tool capability probes.
