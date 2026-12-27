# v0.7.0 Release Checklist

Target: first macOS installable artifact for Vasya AI.

## Build Artifact

Run from the repository root on macOS:

```bash
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python scripts/build_macos_app.py
.venv/bin/python scripts/smoke_macos_app.py
.venv/bin/python scripts/smoke_macos_app.py --launch --timeout 3
.venv/bin/python scripts/build_macos_doctor.py
.venv/bin/python scripts/package_macos_app.py
.venv/bin/python scripts/smoke_macos_zip.py
.venv/bin/python scripts/check_desktop_payload.py build/packaging/release/Vasya-AI-macos-unsigned.zip
.venv/bin/python scripts/smoke_macos_unpacked_zip.py
```

Expected local output:

- `.app`: `build/packaging/dist/Vasya AI.app`
- doctor companion: `build/packaging/doctor-dist/Vasya AI Doctor`
- unsigned ZIP: `build/packaging/release/Vasya-AI-macos-unsigned.zip`

The ZIP wrapper includes both top-level payloads: `Vasya AI.app/` and
`Vasya AI Doctor/`.

## Quality Gates

Before running `doctor --strict`, make sure `.env` has a non-empty
`VASYA_API_AUTH_TOKEN` when `VASYA_API_REQUIRE_AUTH=true`.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall agents apps assistant config core interfaces repositories scripts services tests utils voice main.py
.venv/bin/python scripts/doctor.py --strict --quiet
.venv/bin/python scripts/smoke_macos_zip.py
.venv/bin/python scripts/check_desktop_payload.py build/packaging/release/Vasya-AI-macos-unsigned.zip
.venv/bin/python scripts/smoke_macos_unpacked_zip.py
git diff --check
```

GitHub Actions CI must be green on the release commit before tagging.

## Manual Smoke

- Unzip `Vasya-AI-macos-unsigned.zip` into a clean directory.
- Use a new macOS account. The application creates its own configuration
  under `~/Library/Application Support/Vasya AI/config/` with a generated API token.
  Never distribute a tester profile, .env, credentials or personal voice samples.
- Launch `Vasya AI.app`.
- Run `.venv/bin/python scripts/smoke_macos_unpacked_zip.py --open-launch`.
- Run `Vasya AI Doctor/Vasya AI Doctor --quiet`.
- Confirm the desktop shell appears or starts hidden according to saved config.
- Confirm the app does not overwrite an existing `.env`.
- Confirm first-run setup problems are actionable through docs or `doctor`.

## External Prerequisites To Mention

- Ollama remains external and the configured model must be pulled separately.
- macOS microphone permission is required for voice input.
- macOS Accessibility permission is required for global hotkeys and desktop actions.
- Optional integrations still require their own credentials and local token setup.

## Known Limitations

- The first artifact is unsigned and not notarized.
- Local tester DMG: `bash scripts/release_macos.sh --tester`. Only the ZIP includes Doctor.
- The doctor companion is a separate top-level folder inside the ZIP, not yet an
  in-app diagnostics flow.
- Windows packaging is experimental pending native validation. See [desktop release](DESKTOP_RELEASE.md).
