# Vasya AI Roadmap

This roadmap is intentionally pragmatic.
The goal is to grow Vasya from a local voice MVP into a usable desktop AI system without overengineering the early stages.

## Product direction

The long-term target is a desktop AI assistant that:
- lives as a lightweight desktop presence
- can be triggered by a hotkey or avatar click
- supports voice-first interaction
- manages tasks, calendar, notes, and personal workflows
- can grow through specialized agents such as coding and research/writing agents
- remains local-first where practical
- can later support macOS, Windows, and Linux

## Guiding principles

- Keep the core architecture simple and modular
- Prefer stable local workflows before adding new integrations
- Add external services as adapters, not as the system core
- Reduce setup friction over time until the app feels close to one-click install
- Improve recognition and feedback loops before adding more UI polish
- Ship empty product defaults; keep projects, tasks, notes, tokens, and history
  in user-owned local storage outside the application bundle

## Phase 1: Stabilize the core assistant

Focus:
- improve speech recognition quality and command understanding
- make task and calendar UX more natural
- reduce ambiguity and add confirmation flows
- improve logging and diagnostics

Targets:
- better retry flow when speech is transcribed poorly
- more natural task and event responses
- stronger support for date phrases like `today`, `tomorrow`, `this week`
- clearer error messages for integrations and local failures

Why this matters:
- if voice understanding is unreliable, every later feature feels broken

## Phase 2: Installation and onboarding

Focus:
- make setup dramatically easier

Targets:
- setup automation with a macOS-first MVP path
- environment and dependency validation
- first-run setup flow
- model and integration checks

Likely deliverables:
- `setup_mac.sh`
- `doctor` command or diagnostics script
- guided `.env` creation

Later:
- Windows setup path
- Linux setup path

Installable artifact release track:
- `v0.6.x`: keep improving first-run/setup reliability through scripts,
  diagnostics, CI smoke checks, and documentation.
- `v0.7.0`: ship the first macOS installable artifact (`.app` packaged in
  `.dmg` or equivalent) after the desktop shell and UI refactor are stable.
- `v0.7.x`: add reproducible release automation for signed/notarized macOS
  artifacts when credentials are available.
- Later `v0.8.x+`: add Windows and Linux installers after macOS packaging is
  repeatable, rather than solving all platforms in the first packaging pass.

Installer acceptance criteria:
- runtime state uses a platform-native per-user app-data directory rather than
  the application bundle or launch working directory;
- app upgrades preserve user projects, settings, and indexed personal data;
- a clean machine can install and launch the desktop shell without cloning the
  repository or manually creating a virtualenv;
- first-run still generates/preserves local `.env`, storage, and API auth
  defaults safely;
- `doctor` runs from the packaged app or a bundled companion command and reports
  actionable setup issues;
- CI or a documented release script produces the artifact from a tagged commit;
- release notes list known external prerequisites such as Ollama, microphone
  permission, Accessibility permission, and optional integrations.

Detailed packaging plan:
- [docs/PACKAGING_PLAN.md](docs/PACKAGING_PLAN.md)

Why this matters:
- setup friction is one of the biggest barriers to real usage

## Phase 3: Desktop shell

Focus:
- move from script-style usage to real desktop presence

Current status:
- background hotkey mode is already implemented
- first floating avatar widget MVP is available as `v0.4.0`
- tray-controlled desktop shell groundwork is in progress in `v0.4.x`
- conversational UX, confirmations, and faster chat flow are now in `v0.4.1`
- child game mode and a dedicated game agent are now in `v0.4.2`
- notes memory and Obsidian export landed in `v0.4.3`
- voice responsiveness and child-safe/game UX improved in `v0.4.4`
- two-stage STT, STT quality profiles, smarter recovery, and better clarifications landed in `v0.4.5`
- avatar personalization, built-in skins, custom palette import/export, custom avatar images, and child-mode auto skin switching landed in `v0.4.6`
- first-run onboarding dialog and checklist/progress polish landed in `v0.4.7`
- product shell hover tooltip and status indicator landed in `v0.5.0`
- mini hover tooltips per state landed in `v0.5.1`
- tool registry, routing policy layer, and handoff rules landed in `v0.5.2`
- managed user profile memory, fast-path memory commands, and settings cleanup landed in `v0.5.3`
- Notion adapter MVP with GitHub update sync landed in `v0.5.4`
- conversational speed profile (quick chat + shorter follow-up delay) landed in `v0.5.5`
- voice latency instrumentation and speed report tooling landed in `v0.5.6`
- hotkey-based text command window for precise command input landed in `v0.5.7`
- voice-open text command window, first daily morning show, and faster local fast-lane routing landed in `v0.5.8`
- A/B voice contour metrics, adaptive auto-interrupt thresholds, and hover/tray health hints landed in `v0.5.9`
- API gateway foundation for future mobile/web clients landed in `v0.5.10`
- voice dictation to active focused field (Obsidian-first MVP) landed in `v0.5.19`
- continuous dictation mode with start/stop commands, punctuation helpers, focus-safe guardrails, and optional API target landed in `v0.5.20`
- security hardening baseline (API auth strict mode, secrets storage via keyring, log redaction, safer dictation API host policy) landed in `v0.5.21`
- API/WS rate-limit layer for anti-abuse protection landed in `v0.5.22`
- security test baseline (e2e auth/throttling/log redaction) landed in `v0.5.23`
- managed Obsidian vault bootstrap (folders/templates/frontmatter+links index/recommended plugin manifest) landed in `v0.5.24`
- Memory Center foundation landed in `v0.5.25`: local memory sources/chunks, Markdown artifacts, sync-state tracking, and `/v1/memory/status`
- GitHub/Notion/Obsidian Memory Center sync landed in `v0.5.26` with `/v1/memory/sync`
- Desktop shell Memory Center controls landed in `v0.5.27`: status view and manual sync from the avatar/tray menu
- Background Memory Center sync landed in `v0.5.28` with a desktop-process scheduler
- Memory Center search landed in `v0.5.29` with local provenance-backed retrieval
- Desktop Memory Center search landed in `v0.5.30` through avatar/tray menu actions
- Voice/text Memory Center commands landed in `v0.5.31` for status, sync, and search
- Memory Center recent view landed in `v0.5.32` for latest chunks and "what's new" commands
- Desktop Memory Center recent view landed in `v0.5.33` through avatar/tray menu actions
- Memory Center daily digest landed in `v0.5.34` with local Markdown artifacts and `/v1/memory/digest`
- Desktop Memory Center daily digest action landed in `v0.5.35` through the avatar/tray menu
- Memory Center digest history landed in `v0.5.36` with `/v1/memory/digests`, desktop action, and fast command
- Desktop open-latest digest action landed in `v0.5.37` through the avatar/tray menu
- Memory digest history date-range filters landed in `v0.5.38` through `/v1/memory/digests`
- Memory digest range presets landed in `v0.5.39` through `/v1/memory/digests?range=7d|30d`
- Desktop digest history presets landed in `v0.5.40` with quick 7-day and 30-day tray actions
- Desktop digest history day presets landed in `v0.5.41` with quick today/yesterday tray actions
- Desktop open-digest day actions landed in `v0.5.42` with quick open today/yesterday tray actions
- Memory digest day presets landed in `v0.5.43` through `/v1/memory/digests?range=today|yesterday`
- Memory latest-digest endpoint landed in `v0.5.44` through `/v1/memory/digests/latest`
- Memory latest-digest fast command landed in `v0.5.45` for quick voice/text lookup
- Tray digest UX simplification landed in `v0.5.46` with compact non-duplicative actions
- Tray one-click latest digest action landed in `v0.5.47` with auto-build fallback when no digest file exists
- Memory search UX polish landed in `v0.5.48` with compact scan-friendly result formatting
- Doctor diagnostics baseline landed in `v0.5.49` with structured OK/WARN/FAIL checks and actionable fix hints
- Memory search quick-open actions landed in `v0.5.50` with tray flow to open matched file/URL directly
- Doctor CLI flags landed in `v0.5.51` with `--json`, `--strict`, and `--quiet` for local and CI workflows

Targets:
- menu bar app or lightweight desktop shell
- global hotkey
- floating widget or avatar
- visible states: listening, thinking, speaking, error
- alternate avatar skins and character presentation presets
- user-imported palette themes and optional image-based avatar overrides

Recommended order:
1. hotkey
2. floating widget MVP
3. menu bar app
4. richer avatar and animation
5. compact response bubble and settings
6. skin system and avatar personalization

Why this matters:
- a desktop assistant should feel immediately available, not hidden behind terminal commands

## Phase 3.5: Vasya Project OS

Focus:
- turn Vasya into a cross-platform project operating layer with dashboards,
  voice navigation, and safe agent-backed actions

Product shape:
- **Vasya Project OS** is the broader product track;
- **Vasya Control Center** is the first dashboard interface;
- the first screen shows all active projects, not only `ai_pal`;
- the avatar remains as a lightweight launcher, voice presence, and desktop
  status companion.
- Project OS aggregates existing sources instead of requiring duplicate entry:
  Git owns repository state, task/calendar tools own planning records, and
  Memory Center owns searchable projections with provenance.
- Eva integration starts read-only through Apple Reminders and Apple Calendar.

Targets:
- all-project dashboard with tasks, status, next actions, blockers, git/CI
  signals, and Memory Center context;
- project detail dashboard for one selected project;
- voice/text commands such as "what is next by projects?", "open ai_pal", and
  "show blockers";
- confirmed agent actions for creating tasks, running tests, preparing commits,
  and pushing changes;
- approval inbox and run history for every consequential action;
- scheduled project briefs and watch summaries;
- connector adapter layer for GitHub, Codex, Obsidian, Calendar, and later
  Gmail/Notion/MCP-compatible tools;
- model profiles for chat, project summaries, coding, cheap utility calls, and
  local/offline operation;
- later Creative Studio dashboards built on the same project registry and action
  queue primitives.

Recommended order:
1. project registry foundation;
2. read-only `/v1/projects/status` endpoint;
3. Vasya Control Center web dashboard;
4. voice navigation commands;
5. platform app-data paths and user-owned project registry;
6. backup/restore and the read-only connector contract;
7. Eva ingestion through Apple Reminders and Apple Calendar;
8. unified project detail read model;
9. public macOS release foundation;
10. confirmed agent action queue and approval inbox;
11. Codex bridge, project run history, and scheduled briefs;
12. model profiles and the Creative Studio dashboard.

Release track:
- `v0.8.0`: Vasya Control Center MVP with read-only all-project dashboard.
- `v0.8.1`: project detail pages and richer Memory Center context.
  Include the user-owned project registry and selected read-only planning
  sources before enabling mutating project actions.
- `v0.8.2`: confirmed action queue and approval inbox for safe project
  operations.
- `v0.8.3`: Codex bridge for project work handoff and status reporting.
- `v0.8.4`: project automations and run history.
- `v0.8.5`: connector expansion and model profiles.
- `v0.9.0`: first Creative Studio dashboard.

Digest note, 2026-08-11: model profiles should explicitly include an open-weight local lane.
Use `gpt-oss-20b` as the first candidate for private Memory Center search summaries,
daily/project digests, and low-risk local chat if latency is acceptable. Keep `gpt-oss-120b`
out of the desktop default path; it belongs behind a remote/private server profile. As of
2026-08-12, Muse Glimmer 30B can be added as an experimental local profile because upstream
Meta Models weights and GGUF artifacts are available. Keep it disabled by default until the
target Mac/server passes pinned-revision checks for runtime compatibility, peak memory,
latency, structured tool calls, and safe behavior on representative Project OS tasks.

Detailed Project OS plan:
- [docs/PROJECT_OS_PLAN.md](docs/PROJECT_OS_PLAN.md)

Current ordered implementation queue:
- [docs/EXECUTION_PLAN.md](docs/EXECUTION_PLAN.md)

Why this matters:
- the long-term assistant should not only answer commands; it should show the
  operating picture of the user's projects and coordinate safe next actions

## Phase 4: Structured integrations

Focus:
- extend the assistant without breaking the local core

Targets:
- deeper Google Calendar sync
- deeper Obsidian workflows beyond export
- Notion adapter for workspace-style use
- optional integrations with tools like Todoist or Google Tasks

Recommended architecture:
- keep SQLite as local state
- treat integrations as adapters with `source` and `external_id`

Why this matters:
- this keeps the system coherent and avoids coupling Vasya to one external product

## Phase 5: Agent system

Focus:
- support specialized assistants without turning the codebase into a framework mess

Core idea:
- one orchestrator
- multiple task-specific agents
- clear contracts for inputs, outputs, and tools

Near-term candidates:
- `code_agent`
- `writing_agent`
- `obsidian_agent`
- richer `calendar_agent`

Why this matters:
- the project can grow by adding capabilities instead of rewriting the core

## Priority agents

### Code agent

Should help with:
- reading local codebases
- editing files
- running commands
- writing features, fixes, tests, and docs

### Writing and research agent

Should help with:
- drafting scientific articles
- outlining arguments
- rewriting academic text
- organizing notes for future export to Obsidian

## Obsidian direction

Obsidian should be treated as:
- note memory
- research workspace
- daily log and knowledge base

Not as:
- the main operational database for the assistant

Good future exports:
- meeting notes
- research notes
- daily summaries
- inbox items
- task and project notes

## Suggested version path

- `v0.3.x`: voice reliability, task/calendar UX, better phrasing
- `v0.4.0`: assistant state layer and first floating desktop avatar widget
- `v0.4.1`: conversational UX improvements, confirmation flows, faster chat path
- `v0.4.2`: child game mode and dedicated game agent
- `v0.4.3`: local notes memory and Obsidian export
- `v0.4.4`: voice responsiveness, child-safe UX, and game interaction polish
- `v0.4.5`: two-stage STT, STT quality profiles, smarter recovery, and clearer task/calendar clarifications
- `v0.4.6`: avatar personalization, built-in skins, custom palette import/export, custom avatar image overrides, and child-mode auto skin switching
- `v0.4.7`: first-run onboarding dialog, checklist, and polish
- `v0.5.0`: hover tooltip, status indicator, and more product-like desktop shell polish
- `v0.5.1`: mini hover tooltips per state
- `v0.5.2`: tool registry, routing policy layer, handoff rules, and unified local memory API
- `v0.5.3`: managed user profile memory, faster memory command routing, and settings-based personal memory cleanup
- `v0.5.4`: Notion read/write adapter, GitHub-to-Notion project sync, and fast Notion voice intents
- `v0.5.5`: conversational speed profile with quick chat prompt/model routing and reduced follow-up latency
- `v0.5.6`: voice performance metrics, speed report command, and ultra-fast voice mode tuning
- `v0.5.7`: desktop text command window via hotkey with router integration for Notion/GitHub flows
- `v0.5.8`: voice command for text input window, morning show (weather + quote), and faster local fast-lane routing
- `v0.5.9`: A/B voice contour metrics, adaptive auto-interrupt thresholds, and shell health hints in hover/tray
- `v0.5.10`: API gateway foundation (`apps/api`) for future iOS/Android clients over shared core logic
- `v0.5.11`: context/action layer (selected text context, screenshot-aware prompts, and slash-style quick actions)
- `v0.5.12`: OS action tools with allowlist/confirmation safety, plus role-spec routing and prompt packs for agent behavior
- `v0.5.13`: A/B voice metrics for routing/prompt profiles, role mix visibility, and TTFR/TTA comparison by profile
- `v0.5.14`: optional XTTS backend and hybrid speech mode for better naturalness without losing short-reply speed
- `v0.5.15`: runtime prewarm for STT/Ollama plus more aggressive early fast-path for low-risk intents
- `v0.5.16`: voice-first Obsidian note updates and GitHub README -> Obsidian project sync
- `v0.5.17`: pre-generated morning show cache and fast weather small-talk replies
- `v0.5.18`: streaming/pipeline orchestration, WebSocket realtime mode, modular STT/TTS/LLM registry, and benchmark harness
- `v0.5.19`: voice dictation to active focused field (`os_type_text`), including fast RU phrasings like "добавь текст..." and "продиктуй..."
- `v0.5.25`: Memory Center foundation with provenance-backed local chunks, wiki artifacts, sync cursors, and status API
- `v0.5.26`: source sync into Memory Center for GitHub commits/PRs, Notion page snapshots, and Obsidian vault notes
- `v0.5.27`: desktop Memory Center surface with status summary and sync-now action
- `v0.5.28`: background Memory Center scheduler for periodic non-forced source refresh
- `v0.5.29`: Memory Center search endpoint over local chunks and Markdown artifacts
- `v0.5.30`: desktop Memory Center search action with snippets and provenance paths
- `v0.5.31`: fast voice/text intents for Memory Center status, sync, and search
- `v0.5.32`: recent Memory Center endpoint and voice/text "what's new in memory" command
- `v0.5.33`: desktop Memory Center recent action for latest chunks
- `v0.5.34`: deterministic Memory Center daily digest endpoint and voice/text command
- `v0.5.35`: desktop Memory Center daily digest action
- `v0.5.36`: Memory Center digest history endpoint, desktop action, and voice/text command
- `v0.5.37`: desktop action to open the latest Memory digest file
- `v0.5.38`: digest history date-range filters (`date_from`, `date_to`)
- `v0.5.39`: digest history range presets (`range=7d|30d`)
- `v0.5.40`: desktop digest history presets (7d, 30d)
- `v0.5.41`: desktop digest history day presets (today, yesterday)
- `v0.5.42`: desktop open-digest day actions (today, yesterday)
- `v0.5.43`: digest history day presets (`range=today|yesterday`)
- `v0.5.44`: direct latest digest endpoint (`/v1/memory/digests/latest`)
- `v0.5.45`: latest digest fast command (`memory_digest_latest`)
- `v0.5.46`: tray digest UX simplification (remove duplicate day/week/month actions)
- `v0.5.47`: one-click latest digest tray action with auto-build fallback
- `v0.5.48`: memory search result formatting polish for compact desktop popup reading
- `v0.5.49`: doctor diagnostics baseline with structured status levels and remediation hints
- `v0.5.50`: memory search quick-open actions for direct file/URL opening from tray results
- `v0.5.51`: doctor CLI output/control flags (`--json`, `--strict`, `--quiet`)
- `v0.5.20`: continuous dictation mode (start/stop), punctuation helpers, focus-safe typing guardrails, and optional API text target
- `v0.5.21`: security hardening baseline (strict API auth defaults, keyring-backed integration secrets, log redaction controls, safer dictation API host allowlist)
- `v0.5.22`: API/WS throttling layer (HTTP route limits, WS session/message limits) with anti-abuse logs
- `v0.5.23`: security test baseline (`SEC-007`) with e2e coverage for auth/throttling and real log-redaction writes
- `v0.5.24`: managed Obsidian vault bootstrap (knowledge folder model, templates, metadata/link indexing, plugin-manifest helper)
- `v0.5.x`: fuller desktop shell, richer avatar behavior, and user-imported visual themes
- `v0.6.x`: easier first-run/setup reliability through scripts, doctor checks, and docs
- `v0.7.0`: first macOS installable artifact (`.app`/`.dmg`) after desktop shell stabilization
- `v0.7.x`: reproducible macOS packaging automation, signing/notarization path, and release artifacts
- `v0.8.x`: Windows/Linux installer tracks after macOS packaging is repeatable
- `v0.9.x`: deeper Obsidian workflow and Notion adapter
- `v1.0-rc`: code agent and writing/research agent hardening
- `v1.0`: cross-platform Vasya with simple installation, skins, Obsidian + Notion, stable voice UX, and multi-agent workflows

## Near-term recommendation

If choosing one practical path from here, the best next order is:

1. Make the desktop shell feel more product-like
2. Deepen avatar personalization and user theme import
3. Continue improving speech understanding and recovery UX
4. Add context-aware actions (selected text, screenshot prompts, quick slash actions)
5. Finish the macOS installer release track before broadening packaging to Windows/Linux
6. Deepen adapters such as Obsidian and later Notion

The current desktop UI cleanup is tracked in
[docs/UI_REFACTOR_PLAN.md](docs/UI_REFACTOR_PLAN.md). Keep that work in small,
behavior-preserving PRs until the settings dialog is isolated from
`scripts/avatar_widget.py`.

## Security hardening tracker (v0.5.21)

- [x] API: secure-by-default auth mode (`VASYA_API_REQUIRE_AUTH=true`)
- [x] API: reject unconfigured auth token in protected mode
- [x] WebSocket: query-token auth disabled by default
- [x] Integrations: move sensitive tokens to OS keyring (with local fallback)
- [x] Logging: redact secrets and optionally hide free-text payloads
- [x] Dictation API: enforce host allowlist (`DICTATION_API_ALLOWED_HOSTS`)
- [x] Add rate-limit/throttling for `/v1/chat`, `/v1/pipeline`, `/v1/ws/voice`
- [x] Add security-focused tests for auth, logging redaction, and secret migration

## What 1.0 Means

For Vasya, `1.0` should mean:
- macOS, Windows, and Linux support at a practical level
- installation that feels close to download-and-run
- a polished desktop shell with character presence
- stable and fast voice-first UX
- alternate Vasya skins and personalization
- user-imported themes or images for character customization
- local-first core remains the source of truth
- Obsidian and Notion available as adapters and external views
- multiple specialized agents for different workflows
