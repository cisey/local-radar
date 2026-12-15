# Local Radar Rust migration — owner release gate

- Work only on the `rust-migration` branch for the Rust migration.
- **Do not merge, squash, rebase into, push to, or otherwise change `main` as part of this migration.**
- Do not enable automatic merging, publish a release from main, or publish to Lezzet Atlası.
- The owner must first personally test the Windows application on their PC and then explicitly authorize a separate merge operation. A green CI, downloaded artifact, or a request to continue development is NOT authorization.
- Keep existing Python files and source repositories usable. Use synthetic/local fixtures for automated tests; never run live scans or publish during CI.
- Record actual verified results and incomplete work in rust/README.md and rust/migration_telemetry.json.
