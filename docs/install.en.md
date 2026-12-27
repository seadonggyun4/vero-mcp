# Install MCP plugins through Vero MCP

Start at the [Vero MCP installation entry](../README.md#install). For Truthound, choose Local for nulls, duplicates, aggregate profiling and sampled PII, or Core for additional validation, schema, drift and masking workflows.

Gargli is a QA engine for AI coding agents. It checks the implementation against the design and product brief, then rechecks the agent’s fixes against the same criteria. Choose an operator-reviewed `gargli.json` that defines the commands and their scope. [Gargli configuration and tools](https://github.com/seadonggyun4/Gargli/blob/main/docs/mcp.md)

Add the marketplace once per client and run the install command for the product you want.

After a marketplace rename, register the repository again and install the profiles you use. Check existing plugin entries to avoid duplicate MCP connections and preserve product data grants and project configuration.

## Codex

```bash
codex plugin marketplace add seadonggyun4/vero-mcp
codex plugin add truthound@vero-mcp
# Or:
codex plugin add truthound-core@vero-mcp
# For project QA:
codex plugin add gargli@vero-mcp
```

Gargli requires Git, uv and Python 3.11 or later. Use `gargli-setup` to select the reviewed configuration, then reconnect. The three tools are `gargli_register` (checklist), `gargli_submit` (run the configured checks) and `gargli_status` (result).

To update Gargli on Codex, run `codex plugin marketplace upgrade vero-mcp` followed by `codex plugin add gargli@vero-mcp`. Version 0.12.0 batches states within one submission, verifies each service response and keyboard outcome, and supports independent preview and print tolerances. It also connects required design IDs to an operator-reviewed deployed Chromium checker, with HTML reference comparisons, accessible control behavior and repair evidence. Design checks require Playwright and Chromium provisioning. [Enable design checks](https://github.com/seadonggyun4/Gargli/blob/main/docs/mcp.md#enable-chromium-design-comparisons) Before submitting, use `gargli_status({"preflight":true})` to inspect checklist prerequisites and the available budget without running a checker. [Record a build and deployment](https://github.com/seadonggyun4/Gargli/blob/main/docs/qa.md#record-the-source-used-by-a-deployment) · [Check a local Docker Compose deployment](https://github.com/seadonggyun4/Gargli/blob/main/docs/compose.md) · [Check readiness](https://github.com/seadonggyun4/Gargli/blob/main/docs/qa.md#inspect-readiness-before-submission)

## Claude Code

```bash
claude plugin marketplace add seadonggyun4/vero-mcp
claude plugin install truthound@vero-mcp
# Or:
claude plugin install truthound-core@vero-mcp
```

Truthound requires Git and a plugin-capable client. Truthound needs uv and Python 3.11–3.13. For updates, refresh the marketplace with `codex plugin marketplace upgrade vero-mcp` or `claude plugin marketplace update vero-mcp`, then update only the profiles you already use. In Claude Code, run `claude plugin update truthound@vero-mcp` or `claude plugin update truthound-core@vero-mcp`. In Codex, run `codex plugin add truthound@vero-mcp` or `codex plugin add truthound-core@vero-mcp`. Reconnect and confirm the installed version and a permitted synthetic-data call.

## Claude Desktop ordinary chat

This is separate from Claude Code. Download `truthound-3.3.4.mcpb` for Local or `truthound-3.3.4-core.mcpb` for Core from the [Truthound 3.3.4 release](https://github.com/seadonggyun4/Truthound/releases/tag/v3.3.4) and open it in Desktop, then approve an existing persistent data directory. The two extensions have distinct IDs and compact icons. Restart Desktop after updating and verify both the tool list and an actual synthetic-data call. Keep Codex and Claude Code installed.

For Gargli, open the [0.12.0 Desktop extension](https://github.com/seadonggyun4/Gargli/releases/download/v0.12.0/gargli-0.12.0.mcpb) and choose the reviewed `gargli.json` file. The bundle requires macOS and Python 3.11 or later. The agent needs its own editing tools to repair code.

Installing Truthound alone grants no data access. Existing permissions must not be expanded during an update. Workspace writes, operator control and sensitive results require separate approval. PII findings are sampled estimates; full Core parity through MCP is not verified. See the [product guide](https://www.truthound-docs.tech/en/guides/mcp/) for permissions and limitations.
