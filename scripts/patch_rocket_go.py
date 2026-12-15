from pathlib import Path

source = Path("scripts/MemoryAccessibilityService.kt")
target = Path("android/app/src/main/java/com/memory/newapp/automation/MemoryAccessibilityService.kt")
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(source.read_text())

widget = Path("android/app/src/main/java/com/memory/newapp/overlay/FloatingWidgetService.kt")
if widget.exists():
    s = widget.read_text()
    s = s.replace('"Finding Search"', '"Searching saved Room ID"')
    s = s.replace('"Opening Room Search"', '"Opening matching room"')
    s = s.replace('"Searching Room ID"', '"Searching saved Room ID"')
    s = s.replace('"Opening matching room"', '"Waiting for Rocket GO"')
    s = s.replace('"Room + ID confirmed"', '"Rocket launch countdown"')
    s = s.replace('"Please check the app"', '"Waiting for Rocket launch"')
    s = s.replace('"Set a valid Room ID"', '"Enter a valid Room ID"')
    s = s.replace('"AUTO JOIN: ON"', '"ROOM + ROCKET: ON"')
    widget.write_text(s)

main = Path("android/app/src/main/java/com/memory/newapp/MainActivity.kt")
if main.exists():
    s = main.read_text()
    s = s.replace(
        'Auto Join: Search → Room ID → exact result card → room ID confirmation. Keep Accessibility enabled.',
        'Automation: search saved Room ID → enter matching room → Rocket GO → permission OK → wait for launch → countdown → repeat. Keep Accessibility enabled.'
    )
    s = s.replace(
        'The floating widget controls the shared Hapi/Masti Auto Join flow. It opens Search, enters the saved Room ID, and taps a result only when exactly one large result card is exposed. It reports success only after the same Room ID is visible inside a room.',
        'The floating widget controls one shared Hapi/Masti flow: search the saved Room ID, enter the matching room, tap Rocket GO, accept the permission prompt, wait for Rocket launch, count the configured delay, then repeat. Only labelled Accessibility controls are tapped.'
    )
    main.write_text(s)

print("Installed Room ID search + Rocket GO + launch countdown loop for Hapi and Masti.")
