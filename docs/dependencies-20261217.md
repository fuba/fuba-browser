# Dependency refresh for December 2026

The server uses TypeScript 6.0.3 because typescript-eslint 8.76.0 requires TypeScript below 6.1. The CLI builds independently with TypeScript 7.0.2. The server now uses NodeNext resolution for its ESM imports and loads Node types explicitly.

The updated lockfile includes semver 7.8.6. Both npm audits reported zero vulnerabilities. The server build, lint, type checks, CLI build and all 459 tests passed in the Compose development service.
