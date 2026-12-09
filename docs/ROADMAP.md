# Roadmap

Codex is the current Agent workspace. Its resource pages cover tools, MCP servers and Skills. Dedicated workspaces for additional Agents are deferred.

## Current foundation

- Codex model and connection workflow, capability negotiation, model discovery, save feedback and configuration-file diagnostics.
- Existing CLI-backed workflows for other Agents and shared resources, bounded by the installed CLI's behavior.
- MIT-licensed source distribution with portable paths, read-only diagnostics and an extracted-archive CI check.
- Codex model picker integration with cleanup for unchanged, panel-created entries after the final owning connection is deleted.

## Tools and resources

The [Codex tools inventory](CODEX_TOOLS.md) maps user tasks to the installed CLI and the panel's existing entry points.

1. **Tools.** The inventory identifies dedicated controls, commands available through the workbench and operations that require a terminal.
2. **MCP servers.** The Codex editor preserves stored credentials and other Agents' enablement settings. It reports whether the edit was saved and whether the named server in the Codex configuration file matches. Users can retry synchronization from the saved record.
3. **Skills.** The Codex page shows the installation record, enablement and local file status. Discovery, per-Agent activation, synchronization and shared installation actions follow the capabilities reported by the installed CLI.

For each workflow, review the design before implementation and verify the user-visible result through its normal entry point. Source release acceptance is tracked in the [release checklist](RELEASING.md).

## Current focus

Version 0.1.0 is published as a tagged source pre-release and deployed from build `9d20802f75aa`. Workbench write commands now show target and impact scope before confirmation, and timed-out writes require a read-only state check. The next milestone is release automation and broader CI/browser acceptance. Dedicated workspaces for additional Agents remain deferred.

## Explicitly out of scope until separately designed

- Multi-user accounts, roles, and application-managed authorization.
- Multi-worker operation or distributed job/lock state.
- Arbitrary shell execution, binary installation/upgrades, or automatic host/service configuration.
- Synthetic model lists when an upstream catalog fails.
