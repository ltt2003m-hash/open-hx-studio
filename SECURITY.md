# Security Policy

## Reporting a Vulnerability

If you discover a security issue in `open-hx-studio` (such as XSS in the client-side SVG/DXF/STEP exporters, malformed G-Code generation, or path traversal in CLI/MCP tooling), please report it privately using **GitHub Private Vulnerability Reporting** (`Security -> Advisories -> Report a vulnerability`) on `ltt2003m-hash/open-hx-studio`.

Do not open public issues with exploit payloads, and do not commit API keys, credentials, or private certificates to any branch or pull request.

## Design Boundaries

- **Zero External Runtime Network Calls**: The `web/` workbench is 100% client-side and self-hosted; no user geometry or engineering parameters leave the browser.
- **Local Stdio MCP**: `open-hx mcp` communicates exclusively over local `stdin`/`stdout` JSON-RPC 2.0 streams.
