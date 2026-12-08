# Development Guide

## Architecture Overview

```
fuba-browser/
├── src/
│   ├── main/           # Application entry point
│   ├── browser/        # Browser control logic (Playwright)
│   ├── server/         # REST API server
│   ├── utils/          # Utility functions
│   ├── types/          # TypeScript type definitions
│   └── test/           # Test files
├── dist/               # Compiled JavaScript
└── docker/             # Docker configuration
```

## Key Components

### 1. Application Entry Point (`src/main/index.ts`)
- Launches Playwright browser with Chromium
- Initializes the browser controller
- Starts the API server

### 2. Browser Controller (`src/browser/controller.ts`)
- Manages Playwright browser instance
- Implements browser automation methods
- Handles page content extraction

### 3. REST API Server (`src/server/`)
- Express-based HTTP server
- Route handlers for all endpoints
- Error handling middleware
- `VncPasswordManager` - Per-token VNC password rotation via x11vnc `-passwdfile read:` feature
- `TokenStore` - One-time token management with TTL

### 4. Markdown Converter (`src/utils/markdown.ts`)
- Converts HTML to enhanced Markdown
- Adds element coordinates and selectors
- Identifies interactive elements

## Development Workflow

### Setup Development Environment

```bash
# Clone the repository
git clone git@github.com:fuba/fuba-browser.git
cd fuba-browser

# Install dependencies
npm install

# Build TypeScript
npm run build

# Start the stack (Docker)
docker compose up
```

### Testing

```bash
# Run tests
npm test

# Run tests in watch mode
npm run test:watch
```

### Offline E2E Strategy (No External Internet)

- Use real Playwright + real API routes (no browser/controller mock in E2E).
- Serve fixture pages from a local ephemeral HTTP server (`127.0.0.1`) inside the test process.
- Add request blocking in Playwright context to allow only:
  - `127.0.0.1` / `localhost`
  - `about:`, `data:`, `blob:`
- Verify each API group (`browser`, `content`, `snapshot`, `wait`, `getter`, `input`, `storage`, `session`, `state`, `debug`, `export`, `system`, `web-vnc`) against local fixtures.
- Keep unit tests for edge cases and fast feedback; use offline E2E for end-to-end behavior coverage.

### Code Quality

```bash
# Type checking
npm run typecheck

# Linting
npm run lint
```

## Adding New Features

### 1. New API Endpoint

Add route in `src/server/routes/browser.ts` (routers are mounted under `/api`, so use the path without the `/api` prefix):
```typescript
router.post('/new-feature', async (req, res) => {
  try {
    const result = await browserController.newFeature(req.body);
    res.json({ success: true, data: result });
  } catch (error) {
    res.status(500).json({ success: false, error: error.message });
  }
});
```

### 2. New Browser Control Method

Add method in `src/browser/controller.ts`:
```typescript
async newFeature(params: any): Promise<any> {
  await this.connect();
  // Implementation using the Playwright API
  return result;
}
```

### 3. New Type Definitions

Add types in `src/types/browser.ts`:
```typescript
export interface NewFeatureRequest {
  param1: string;
  param2: number;
}
```

## Browser Control (Playwright)

Browser control is implemented with the [Playwright](https://playwright.dev/) API
(`Page` / `BrowserContext`), not raw Chrome DevTools Protocol. Key areas:
- Navigation & screenshots: `page.goto()`, `page.screenshot()`
- Element interaction: `page.click()`, `page.fill()`, `page.hover()`, etc.
- JavaScript execution: `page.evaluate()`
- DOM / accessibility inspection for the snapshot system

Reference: https://playwright.dev/docs/api/class-page

## Building for Production

```bash
# Build TypeScript
npm run build

# Build Docker image
docker build -t fuba-browser .
```

## Docker Development

```bash
# Build Docker image
docker build -t fuba-browser .

# Run the server
docker compose up -d --build
```

Run npm and other tooling against the checkout through `scripts/dev.sh`.
It starts the compose `dev` service as the user who owns the checkout.
Never bind-mount the checkout into a container that runs as root.
Files it writes into `node_modules/`, `dist/` or `cli/` become root-owned and break host-side `npm ci` and `tsc`.

```bash
scripts/dev.sh npm ci
scripts/dev.sh npm test        # uses the image's Chrome at /opt/chrome/chrome
scripts/dev.sh npm run build
scripts/dev.sh                 # interactive shell
```

If an older run already left root-owned files, fix them once with `sudo chown -R "$(id -u):$(id -g)" .`.
Then delete `.tsbuildinfo`, because tsc replays the write errors it recorded there.

## Future Enhancements

1. **Operation Recording**: 
   - Capture user interactions
   - Store as reproducible scripts
   - Train LLM on recorded patterns

2. **Enhanced Element Detection**:
   - Machine learning for element classification
   - Visual similarity matching
   - Semantic element grouping

3. **Performance Optimization**:
   - Connection pooling for multiple windows
   - Caching frequently accessed content
   - Parallel request processing
