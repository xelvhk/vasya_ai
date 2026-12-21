#!/bin/bash
# Prepare a signed DMG locally. Does not publish to GitHub.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -m)" == arm64 ]]
case "${1:-}" in
  --tester) name="Vasya-AI-macOS-arm64-unsigned.dmg" ;;
  "")
    : "${VASYA_DEVELOPER_ID:?Set the Developer ID Application signing identity}"
    : "${VASYA_NOTARY_PROFILE:?Set the notarytool keychain profile name}"
    [[ "$VASYA_DEVELOPER_ID" == "Developer ID Application: "* ]]
    python scripts/build_macos_app.py
    name="Vasya-AI-macOS-arm64.dmg" ;;
  *) exit 2 ;;
esac
python scripts/smoke_macos_app.py
app="build/packaging/dist/Vasya AI.app"
python scripts/check_desktop_payload.py "$app"
out="build/packaging/release"
mkdir -p "$out"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
ditto "$app" "$stage/Vasya AI.app"
ln -s /Applications "$stage/Applications"
dmg="$out/$name"
hdiutil create -ov -format UDZO -volname "Vasya AI" -srcfolder "$stage" "$dmg"
hdiutil verify "$dmg"
if [[ "${1:-}" == --tester ]]; then
    (cd "$out" && shasum -a 256 "$name" > "$name.sha256")
    exit 0
fi
codesign --force --timestamp --sign "$VASYA_DEVELOPER_ID" "$dmg"
xcrun notarytool submit "$dmg" --keychain-profile "$VASYA_NOTARY_PROFILE" --wait
xcrun stapler staple "$dmg"
xcrun stapler validate "$dmg"
spctl -a -t open --context context:primary-signature -v "$dmg"
(cd "$out" && shasum -a 256 Vasya-AI-macOS-arm64.dmg > Vasya-AI-macOS-arm64.dmg.sha256)
