# Roadmap

Priorities follow the product direction: Codex first, a carefully designed interface, then gradual expansion to other Agents. This is a direction, not a promise or a claim that every CLI command is a dedicated UI feature.

## Current foundation

- Codex model and connection workflow, capability negotiation, model discovery, save feedback and configuration-file diagnostics.
- Existing CLI-backed workflows for other Agents and shared resources, bounded by the installed CLI's behavior.
- Portable runtime paths, isolated developer checks, read-only diagnosis and allowlisted source packaging are being established in this milestone.

## Next areas

1. Finish the portable/open-source release baseline: reviewer-tested source export, installation guidance, deployment acceptance, and maintainer license choice.
2. Collect real user feedback on Codex connection editing, narrow-screen behavior and failure recovery.
3. Select one additional Agent based on its native configuration format, preserve its existing data, and design/test its dedicated workflow before implementation.
4. Repeat that capability-driven process for later Agents rather than assuming that all providers, authentication methods, or model fields behave alike.

## Explicitly out of scope until separately designed

- Multi-user accounts, roles, and application-managed authorization.
- Multi-worker operation or distributed job/lock state.
- Arbitrary shell execution, binary installation/upgrades, or automatic host/service configuration.
- Synthetic model lists when an upstream catalog fails.
