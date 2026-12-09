# Codex tools and resource workflows

This inventory uses the panel's command registry and the help output of cc-switch 5.11.4. Check the installed CLI's help when deploying a different version. A command in the workbench can require upstream credentials, a network connection or an interactive terminal.

| User task | Existing entry and CLI | Scope and result | Interface decision |
| --- | --- | --- | --- |
| Configure a model or switch providers | Codex model workspace; `provider`, `use` | Existing provider record and the Codex configuration file; the panel can verify the file after apply | Keep the model drawer, diagnostics and revision-bound retry |
| Manage a Codex login | Account/login workflow; `auth` | Device login job and CLI account state; the operator can inspect progress or cancel | Keep the login workflow |
| Edit an MCP connection | MCP list and editor; `mcp enable`, `mcp disable` | Service definition is shared. Target the Codex enable flag and verify the named entry in the Codex TOML file | Provide a dedicated Codex editor, a separate saved/sync result and a retry action |
| Enable an installed Skill | Skills list; `skills enable`, `skills disable`, `skills sync` | Installation, Codex enablement and the files available to Codex are separate observable states | Show the three states and their supported actions |
| Discover Skills | `skills discover`, `skills repos` | Discovery uses configured repositories. Availability depends on the installed CLI, configured sources and network | Show discovery separately from installed Skills. Surface upstream failures |
| Search the public marketplace | Built-in skills.sh search on the Codex Skills page | Results include the skill name and source. Search does not install anything | Select a result, review its source and confirm installation for Codex |
| Install or update Skill contents | Codex Skills actions for `skills install <SPEC>` and `skills update`; workbench for `skills check-updates` | Install selects a full repository key. Update can affect the managed source used by multiple Agents | Review the source and scope in the confirmation. Recheck installed state after a failure |
| Remove a Skill | Codex Skills actions for `skills disable` and `skills uninstall` | Uninstall removes the managed installation and can affect multiple Agents. Disabling it for Codex has a narrower scope | Use Codex disable for per-Agent removal. Uninstall has a separate confirmation |
| Manage reusable prompts | Prompt editor; `prompts` | Prompt records and the selected Agent's active prompt | Keep the existing editor and activation workflow |
| Inspect configuration or environment | Workbench; `config`, `settings`, `env` | Individual subcommands range from read-only inspection to mutations of shared state | Read the selected subcommand's fields, require confirmation for execution and show the CLI result |
| Manage routing and failover | Workbench; `proxy`, `failover` | May affect routing for more than one Agent | Keep advanced controls in the workbench |
| Inspect sessions, daemon or imports | Workbench; `sessions`, `daemon`, `deeplink` | Scope follows the chosen subcommand. Long-running and interactive operations require a terminal where indicated | Keep discrete commands in the workbench and expose their result |

## Acceptance

The Codex workbench distinguishes a read-only `skills list`, `skills disable` for the selected Codex installation, and `skills uninstall` for the shared installation. The confirmation identifies the skill for either write. Review the enabled Agents before confirming a shared uninstall. After a timeout, reread the installation and Codex files before deciding whether to repeat the operation. Other timed-out workbench writes stay locked until a read-only state check succeeds.

Use an isolated CLI home, database and Codex directory. Seed an existing MCP server with a credential and an enable flag for another Agent. Edit the server for Codex, verify the flag and stored credential survive, and inspect the Codex file. Induce a synchronization failure and retry the saved settings. A file match verifies configuration only; starting a server or connecting to a remote MCP endpoint is a separate operation.

For Skills, use a small local fixture containing a `SKILL.md`. Check the installed record, enable it for Codex, verify the file is available in the selected Codex home, and disable it. Verify that a second Agent retains its original setting. Exercise the error path with unavailable commands and unavailable resources. Check the same controls with keyboard input and a narrow viewport.
