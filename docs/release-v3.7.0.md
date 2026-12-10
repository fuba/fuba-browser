# v3.7.0 release

This minor release adds two features and rolls up the security and dependency updates since v3.6.3.

- #247: native WebMCP tools are exposed through a Streamable HTTP MCP server.
- #243: the advertised browser identity (platform, brands, version metadata, mobile settings) is derived from the configured user agent, with `GET/POST /api/identity` and the `FUBA_BROWSER_USER_AGENT` override.
- #241: Chrome is updated to address CVE-2026-76024.
- #233, #251: high-severity vite advisories and the November 2026 Node.js security release.
- #260: `scripts/dev.sh` and the compose `dev` service run development tooling as the checkout owner. The Dockerfile now has a `toolchain` stage; the production image keeps the same contents, user and entrypoint.
- Dependency updates, including Playwright 1.65.2 and the Node.js 26.14.0 base image.

Validation: every merged PR passed CI. The #247 squash commit carried `[skip ci]`, so main CI did not run for it. Its tree is identical to the PR head that passed CI, and this release PR runs CI on that same main. Locally, lint, build and all 459 tests passed through `scripts/dev.sh`.

The root package and lockfile are synchronized to 3.7.0; the CLI keeps its independent version. The release tag triggers multi-platform Docker publishing.
