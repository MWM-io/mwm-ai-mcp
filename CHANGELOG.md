# Changelog

## 0.34.1 — 2026-12-17

- Keep the Claude plugin at `plugins/mwm-ai` and move the Codex manifest, MCP
  configuration, and artwork to the parent folder. Both marketplaces still
  install `mwm-ai@mwm` and use the same thirteen skills.
- Remove the inline icon path from the plugin README. Check the files in the
  Claude submission folder and keep the existing ZIP layouts for OpenAI.
- Declare the OAuth authorization, token, and dynamic client registration
  URLs in the OpenAI submission and Codex configuration.
- Preserve the production OAuth server, resource, default scope and disabled
  OpenID Connect setting when updating the OpenAI plugin.
- Limit the OpenAI manifest to 25 keywords and check the limit before packaging.

## 0.34.0 — 2026-12-17

- The assistant prepares visuals and you make them: icon, screenshot, App Store
  header, event, and Google Play tools keep their brief in the app's Studio in
  MWM Console, where you select Generate. Preparing generates and bills nothing.
- Generated images, files, and image links are no longer returned in the chat;
  the assistant works from a visual's Studio reference once it is made.
- Update the skills, the two visual commands, the documentation, and the OpenAI
  review case to say what is ready to generate and where.

## 0.32.4 — 2026-11-17

- Separate Claude's native `.mcp.json` from Codex's explicitly referenced
  `.mcp.codex.json`, so the repository itself meets Claude's directory allowlists.
- Keep OpenAI's OAuth metadata, scopes, onboarding, interface, review cases,
  version header, and Codex tool timeout in the OpenAI distribution.
- Generate the portable root `mcp.json` only for the OpenAI submission ZIP.
- Remove directory-only privacy metadata from Claude's manifest as requested
  by review; the privacy URL remains in the OpenAI manifest and documentation.
- Add regression checks for Claude's remote MCP, OAuth, and `package.json`
  field lists and for all three package formats.

## 0.32.3 — 2026-11-16

First release prepared for the public `MWM-io/mwm-ai-mcp` distribution.

- Publish the plugin, skills, distribution scripts, and documentation under MIT.
- Add installation guides for ChatGPT, Claude web/Desktop/Cowork, Claude Code,
  Codex, Cursor, VS Code/GitHub Copilot, Gemini CLI, and other MCP clients.
- Explain OAuth, store connections, client compatibility, updates, and removal.
- Separate native Claude metadata from Codex/OpenAI metadata.
- Add a Claude-specific ZIP and include the license and Claude icon in packages.
- Keep the thirteen workflow skills and production MCP endpoint; fix a research
  skill sentence that failed the existing packaging lint.
