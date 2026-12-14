# BLACKLIST

Android Kotlin source project for a user-controlled Hapi/Masti room-navigation assistant.

## Repository contents
- `BLACKLIST-Android-Source.zip` — Android Studio source archive currently stored in this repository.
- `.github/workflows/build-from-zip.yml` — extracts the archive and attempts a debug APK build on pushes to `main` or manual workflow dispatch.

## Build status
The build workflow has been added, but no GitHub Actions run has been returned yet. Therefore an APK build is **not verified**. A successful cloud build also does not replace testing on the actual Android device.

## Important
The accessibility flow depends on the target apps exposing their Search control, editable Room ID field, result card, and room header through Android Accessibility. Verify the package IDs and UI labels on-device before relying on automatic room entry. Automation should remain user-controlled and can be paused from the floating widget.
