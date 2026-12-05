# Roadmap

Codex is the current Agent workspace. The next development milestone focuses on tools, MCP servers and Skills used with Codex. Dedicated workspaces for additional Agents are deferred.

## Current foundation

- Codex model and connection workflow, capability negotiation, model discovery, save feedback and configuration-file diagnostics.
- Existing CLI-backed workflows for other Agents and shared resources, bounded by the installed CLI's behavior.
- MIT-licensed source distribution with portable paths, read-only diagnostics and an extracted-archive CI check.
- Codex model picker integration with cleanup for unchanged, panel-created entries after the final owning connection is deleted.

## Next milestone

1. **Tools.** Inventory the operations exposed by the installed CLI and the existing command workbench. Identify which Codex tasks need dedicated controls, including how users can see the result or recover from a failed command.
2. **MCP servers.** The panel already lists server records, edits their configuration and calls `mcp sync`. Start with one server in an isolated Codex home and verify that editing it preserves stored credentials and other Agents' enablement settings.
3. **Skills.** The panel lists installed records. The current CLI exposes `skills discover`, `skills enable`, `skills disable` and `skills sync`. Verify those operations against temporary data and design the management interface around the capabilities available in the user's installed CLI.

For each workflow, review the design before implementation and verify the user-visible result through its normal entry point. Source release acceptance is tracked in the [release checklist](RELEASING.md).

## Explicitly out of scope until separately designed

- Multi-user accounts, roles, and application-managed authorization.
- Multi-worker operation or distributed job/lock state.
- Arbitrary shell execution, binary installation/upgrades, or automatic host/service configuration.
- Synthetic model lists when an upstream catalog fails.
