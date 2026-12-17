# Fuba Browser

Docker-based browser automation tool with REST API and CLI for LLM agents

## Overview

Fuba Browser is a Chromium-based browser automation tool that runs in Docker and provides a REST API for LLM agents like Claude Code. It solves the token consumption problem of Chrome DevTools MCP by offering a streamlined REST API interface with Web VNC access.

## Features

- **WebMCP bridge** exposes page tools to MCP clients over Streamable HTTP ([guide](doc/WEBMCP.md))
- **REST API** for browser control (navigation, clicking, typing, scrolling)
- **CLI tool (`fbb`)** for command-line automation
- **LLM docs endpoint** (`/api/docs`) with bundled markdown export
- **Snapshot/Ref system** - Accessibility tree with element refs for fast, deterministic targeting
- **Page content extraction** as extended Markdown format
- **Wait API** - Wait for selectors, text, URL patterns, page load
- **Keyboard/Mouse control** - Press keys, mouse move, click, wheel
- **Storage management** - localStorage, sessionStorage access
- **Authentication state** - Save/load browser state (cookies, storage)
- **Debug tools** - Console logs, errors, JavaScript eval, element highlight
- **UA-derived identity** - Configure UA, Client Hints and navigator values together via `/api/identity` ([scope and limitations](doc/IDENTITY.md))
- **Network inspection/export API** - Request log, response body fetch, and file save (`/api/network*`)
- **Download capture API** - Intercept and retrieve browser-initiated file downloads (`/api/download*`)
- **Web VNC** for remote GUI access
- **Docker-based deployment** with X11 support
- **Japanese font support** (Noto Sans CJK & Noto Serif CJK)
- **Egress proxy** - Shared exit server with private network blocking and mTLS authentication

## Installation

### Using Launcher Script (Recommended)

Download and install the launcher script:

```bash
# Download the script
curl -fsSL https://raw.githubusercontent.com/fuba/fuba-browser/main/fuba-browser.sh -o fuba-browser.sh
chmod +x fuba-browser.sh

# Install to /usr/local/bin (optional, requires sudo)
./fuba-browser.sh install

# Start the browser
fuba-browser start
```

The launcher script automatically pulls the Docker image and manages the container.

### Using Docker Directly

Pull the image from GitHub Container Registry:

```bash
docker pull ghcr.io/fuba/fuba-browser:3.6.0

# Or use the latest version
docker pull ghcr.io/fuba/fuba-browser:latest
```

Run the container:

```bash
docker run -d \
  --name fuba-browser \
  -p 39000:39000 \
  -p 39001:6080 \
  --shm-size=2g \
  ghcr.io/fuba/fuba-browser:3.6.0
```

### Building from Source

```bash
git clone https://github.com/fuba/fuba-browser.git
cd fuba-browser
npm ci
npm run build
docker compose up
```

## Quick Start

### Start the Browser

```bash
# Using launcher script
fuba-browser start

# Or using docker compose (from source)
docker compose up

# Access points:
# - REST API: http://localhost:39000
#   - discovery: GET /, GET /api, GET /llms.txt
# - Web VNC (auto-login): see "Web VNC Access" section below
# - Web VNC (manual): http://localhost:39001/vnc.html
# - Raw VNC (5900) is not exposed by default
```

### Launcher Script Commands

For running containers, see [guarded updates and recovery](docs/safe-update.md).
Standalone launcher installations need `FBB_UPDATE_TOOL` set to the trusted
`scripts/safe-update.py` path. Older browsers require a drained maintenance window.

```bash
fuba-browser start                    # Start the container
fuba-browser stop                     # Stop the container
fuba-browser restart                  # Restart the container
fuba-browser update                   # Pull and update an idle browser
fuba-browser status                   # Show container status
fuba-browser logs                     # Show container logs

# Multiple instances
fuba-browser start -n browser1 -p 39000 -w 39001
fuba-browser start -n browser2 -p 39100 -w 39101

# With VNC port exposed
fuba-browser start -v 5900

# Enable hardware WebGL/WebGPU (auto-detect one supported GPU)
fuba-browser start --gpu
fuba-browser start --gpu nvidia
fuba-browser start --gpu amd
```

### Hardware GPU acceleration

Hardware acceleration is off by default. Use `--gpu` to enable Chromium's
ANGLE/Vulkan path. A bare `--gpu` detects NVIDIA or AMD on Linux; if both are
present, specify `--gpu nvidia` or `--gpu amd` explicitly. The launcher passes
only the selected vendor's devices into the container.

NVIDIA requires a working NVIDIA driver and NVIDIA Container Toolkit. AMD
requires `/dev/dri` and Mesa Vulkan support. At startup fuba-browser checks the
actual Chromium WebGL renderer and exits if it is a software fallback or does
not match the requested vendor. WebGL 1 and WebGL 2 are available; WebGPU is
available from secure origins when supported by the selected driver.

For direct Docker usage, NVIDIA needs the NVIDIA Container Toolkit:

```bash
docker run -d --name fuba-browser \
  --gpus all \
  -e NVIDIA_DRIVER_CAPABILITIES=graphics,utility,display \
  -e FUBA_GPU_MODE=nvidia \
  -p 39000:39000 -p 39001:6080 --shm-size=2g \
  ghcr.io/fuba/fuba-browser:latest
```

For AMD, pass its DRM render node and the host's render group ID. The render-device
path can vary by host:

```bash
AMD_RENDER_GID="$(stat -c '%g' /dev/dri/renderD128)"
docker run -d --name fuba-browser \
  --device /dev/dri/renderD128 \
  --group-add "$AMD_RENDER_GID" \
  -e DRI_PRIME=1 \
  -e FUBA_GPU_MODE=amd \
  -p 39000:39000 -p 39001:6080 --shm-size=2g \
  ghcr.io/fuba/fuba-browser:latest
```

If the host uses a different render node, substitute that node in the
`stat` command. The launcher performs this device and GID mapping automatically.

## Security / Threat Model

Fuba Browser is designed as a **personal / operator-controlled automation tool** for LLM agents and local workflows.
It exposes powerful browser-control APIs on purpose, including:

- reading cookies / storage / page state
- executing arbitrary page-context JavaScript via `/api/eval`
- issuing one-time noVNC access tokens

This is **not** intended to be safely internet-exposed as-is.

Recommended operating assumptions:

- run on trusted machines / trusted networks
- avoid publishing the API directly to the public internet
- treat `/api/eval` input as trusted code only
- enable CORS only for explicitly trusted web origins

If you deploy it in shared or untrusted environments, add your own network controls and authentication in front of the API.

### Install CLI

```bash
cd cli
npm install
npm link
```

### Basic Usage

```bash
# Navigate to a page
fbb open https://example.com

# Get page snapshot with element refs
fbb snapshot -i

# Click using ref
fbb click @e1

# Fill form
fbb fill @e2 "user@example.com"

# Take screenshot
fbb screenshot output.png

# Get bundled docs for LLM context
fbb docs --llm --raw

# Save authentication state
fbb state save auth.json

# Load authentication state
fbb state load auth.json --navigate
```

## WebMCP to MCP bridge

Connect a Streamable HTTP MCP client to `http://localhost:39000/mcp`, then open a
WebMCP-enabled page using the existing navigation API or browser UI. The page's
tools appear directly in MCP `tools/list`, with their original names and input
schemas. `tools/call` executes them in the logged-in browser page.

```json
{
  "mcpServers": {
    "fuba-browser": {
      "type": "http",
      "url": "http://localhost:39000/mcp"
    }
  }
}
```

The bridge reports tool changes through `notifications/tools/list_changed`.
It supports native `document.modelContext` and the legacy
`navigator.modelContextTesting` API. Chromium's WebMCP feature flags are enabled
at browser startup. See [WebMCP bridge](doc/WEBMCP.md) for lifecycle, frame handling,
and access controls.

## CLI Commands

### Navigation
```bash
fbb open <url>          # Navigate to URL
fbb snapshot [options]  # Get accessibility snapshot with refs
```

### Interaction
```bash
fbb click <selector>    # Click element (CSS selector or @ref)
fbb dblclick <selector> # Double-click element
fbb type <selector> <text>
fbb fill <selector> <text>
fbb hover <selector>
fbb focus <selector>
fbb check <selector>
fbb uncheck <selector>
fbb select <selector> <value>
fbb scroll <direction> [px]
```

### Wait
```bash
fbb wait selector <selector>
fbb wait text <text>
fbb wait url <pattern>
fbb wait load [state]
fbb wait timeout <ms>
```

### Keyboard/Mouse
```bash
fbb press <key>
fbb mouse move <x> <y>
fbb mouse wheel <deltaY>
```

### Information
```bash
fbb get title
fbb get url
fbb docs [docId]
fbb get text <selector>
fbb get html <selector>
fbb get value <selector>
fbb get attr <selector> <attr>
fbb get count <selector>
fbb get box <selector>
fbb is visible <selector>
fbb is enabled <selector>
fbb is checked <selector>
```

### Storage
```bash
fbb storage local list
fbb storage local get <key>
fbb storage local set <key> <value>
fbb cookies list
fbb cookies clear
```

### State Management
```bash
fbb state save <path>   # Save cookies, localStorage, sessionStorage
fbb state load <path>   # Load saved state
fbb state info          # Show current state info
```

### Content
```bash
fbb content             # Get page content (HTML, markdown, elements)
fbb elements            # Get interactive elements
```

### Debug
```bash
fbb eval <script>       # Execute JavaScript
fbb highlight <selector>
fbb console
fbb errors
fbb screenshot [path]
fbb health              # Check API server health
```

### Download
```bash
fbb download wait [-t timeout]          # Wait for next browser download
fbb download list                       # List tracked downloads
fbb download get <id> [path] [--binary] # Get metadata or save file
fbb download clear                      # Clear download history
```

### System
```bash
fbb reset               # Reset browser (close and reinitialize)
fbb vnc                 # Generate a one-time noVNC access URL
fbb vnc --vnc-host <host:port>  # Specify VNC host for redirect
```

## Web VNC Access

Fuba Browser provides token-based Web VNC access via noVNC. Each token is one-time use and carries a unique VNC password that expires automatically.

### Port Architecture

| Port | Location | Service |
|------|----------|---------|
| 39000 | Host / Container | API server (Express) |
| 6080 | Container only | noVNC (websockify) |
| 39001 | Host only | Mapped to container's 6080 via `-p 39001:6080` |
| 5900 | Container only | x11vnc (raw VNC) |

> **Note**: noVNC listens on port **6080 inside the container**. The host port `39001` is the Docker port mapping. When running `docker run`, you must map host port to container port 6080: `-p 39001:6080`. The `VNC_WEB_PORT` environment variable controls only the port used in redirect URLs (default: 39001), not the container's listen port.

### Access Flow

```bash
# 1. Start the container
docker run -d --name fuba-browser \
  -p 39000:39000 \
  -p 39001:6080 \
  --shm-size=2g \
  ghcr.io/fuba/fuba-browser:latest

# 2. Issue a one-time token
TOKEN=$(curl -s -X POST http://localhost:39000/api/web-vnc/token | jq -r '.data.token')
#   Response: {"success":true,"data":{"token":"abc123...","expiresAt":"..."}}
#   Note: Token is in .data.token (nested), not .token

# 3. Open in browser - auto-redirects to noVNC with auto-connect
open "http://localhost:39000/web-vnc?token=${TOKEN}"
#   → 302 redirect to http://localhost:39001/vnc.html#password=...&autoconnect=1
```

### With External Host Access

When accessing from a different machine, specify `vncHost` so the redirect points to the correct host:

```bash
TOKEN=$(curl -s -X POST -H 'Content-Type: application/json' \
  -d '{"vncHost":"myserver:39001"}' \
  http://myserver:39000/api/web-vnc/token | jq -r '.data.token')

open "http://myserver:39000/web-vnc?token=${TOKEN}"
```

### Using CLI

```bash
fbb vnc                              # Local access
fbb vnc --vnc-host myserver:39001    # Remote access
```

## Architecture

- **Container**: Docker with X11/Xvfb
- **Browser**: Playwright + Chromium
- **Backend**: Node.js + TypeScript
- **API Server**: Express
- **Browser Control**: Playwright API
- **Remote Access**: noVNC + x11vnc
- **CLI**: Commander.js + chalk

## Resource Configuration

The container is configured with generous resource limits to handle heavy websites:

- **Memory Limit**: 10GB
- **Memory Reservation**: 4GB
- **CPU Limit**: 4 cores
- **CPU Reservation**: 2 cores
- **Shared Memory**: 2GB

These settings can be adjusted in `docker-compose.yml` based on your system resources.

## Environment Variables

### Browser

| Variable | Default | Description |
|----------|---------|-------------|
| `HEADLESS` | `true` | Set to `false` for headed mode (Docker default is `false`) |
| `DEVICE_SCALE_FACTOR` | `2` | Device scale factor for HiDPI (see note below) |
| `LOCALE` | `ja-JP` | Browser locale (e.g., `en-US`, `ja-JP`, `ko-KR`) |
| `TIMEZONE_ID` | `Asia/Tokyo` | Timezone ID (e.g., `America/New_York`, `Europe/London`) |
| `VIEWPORT_WIDTH` | `1200` | Playwright viewport width |
| `VIEWPORT_HEIGHT` | `2000` | Playwright viewport height |

### Display

| Variable | Default | Description |
|----------|---------|-------------|
| `DISPLAY_WIDTH` | `1200` | Xvfb virtual display width |
| `DISPLAY_HEIGHT` | `2000` | Xvfb virtual display height |

### Proxy

| Variable | Default | Description |
|----------|---------|-------------|
| `PROXY_SERVER` | (none) | Proxy server URL (e.g. `http://host.docker.internal:13128`) |
| `PROXY_BYPASS` | (none) | Comma-separated list of hosts to bypass proxy |

### Server

| Variable | Default | Description |
|----------|---------|-------------|
| `API_PORT` | `39000` | API server port |
| `API_BODY_LIMIT` | `20mb` | Request body size limit for JSON/form endpoints |
| `API_CORS_ORIGINS` | (disabled) | Comma-separated CORS allowlist (e.g. `http://localhost:3000,https://example.com`). Set `*` only if you intentionally want wildcard CORS. |
| `VNC_WEB_PORT` | `39001` | Port used in noVNC redirect URLs. Must match the host port mapped to container's 6080 (i.e., `-p <VNC_WEB_PORT>:6080`) |
| `VNC_TOKEN_TTL_SECONDS` | `300` | One-time VNC token TTL in seconds |
| `DOCS_REF` | `v<APP_VERSION>` | Git ref used by `/api/docs` (e.g. `v2.0.1`, `main`) |
| `DOCS_BASE_URL` | derived from `DOCS_REF` | Full base URL override for `/api/docs` markdown sources |

### Notes on Display and Viewport Settings

**`DISPLAY_WIDTH`/`HEIGHT` vs `VIEWPORT_WIDTH`/`HEIGHT`**:

- `DISPLAY_WIDTH`/`DISPLAY_HEIGHT` — Xvfb virtual display resolution. This is the size of the virtual X11 desktop that x11vnc captures and noVNC displays.
- `VIEWPORT_WIDTH`/`VIEWPORT_HEIGHT` — Playwright browser viewport size. This is the CSS pixel size of the browser window, which determines page layout and `getBoundingClientRect()` values.
- Typically both should be set to the same value. If the viewport is larger than the display, parts of the browser window will be off-screen in VNC.

**`DEVICE_SCALE_FACTOR` and screenshot coordinates**:

With `DEVICE_SCALE_FACTOR=2` (default):
- Viewport: `1200×2000` (CSS pixels)
- Screenshot output: `2400×4000` (physical pixels = viewport × scale factor)
- `getBoundingClientRect()` returns CSS pixel coordinates
- To map CSS coordinates to screenshot pixel coordinates, multiply by `DEVICE_SCALE_FACTOR`

Example: An element at CSS position `(100, 200)` with size `(50, 30)` will be at pixel position `(200, 400)` with size `(100, 60)` in the screenshot when `DEVICE_SCALE_FACTOR=2`.

Example usage in docker-compose.yml:

```yaml
services:
  fuba-browser:
    environment:
      - LOCALE=en-US
      - TIMEZONE_ID=America/New_York
      - DISPLAY_WIDTH=1920
      - DISPLAY_HEIGHT=1080
      - VIEWPORT_WIDTH=1920
      - VIEWPORT_HEIGHT=1080
```

## Claude Code Integration

fuba-browser provides a [Claude Code](https://claude.com/claude-code) skill for quick setup.

### Using the skill in this repo

Clone the repo and run `/fuba-browser-setup` in Claude Code. It will detect or start the container, issue a VNC URL, and show API/CLI usage.

### Installing the skill in your own project

Copy or symlink the skill into your project's `.claude/skills/`:

```bash
# Symlink (if fuba-browser repo is local)
ln -s /path/to/fuba-browser/skills/fuba-browser-setup .claude/skills/fuba-browser-setup

# Or copy
cp -r /path/to/fuba-browser/skills/fuba-browser-setup .claude/skills/
```

Then run `/fuba-browser-setup` in Claude Code from your project.

## Documentation

- [CLI Reference](cli/README.md)
- [API Reference](doc/API.md)
- [Usage Guide](doc/USAGE.md)
- [Egress Proxy Guide](doc/PROXY.md)
- [Development Guide](doc/DEVELOPMENT.md)

## Acknowledgments

The API design and CLI tool were inspired by [vercel-labs/agent-browser](https://github.com/vercel-labs/agent-browser). The Snapshot/Ref system for accessibility tree-based element targeting is based on their approach.

## License


This project is licensed under the [MIT License](LICENSE).

Third-party components included in the Docker image are distributed under their
respective licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for details.
