from pathlib import Path
source = Path("scripts/MemoryAccessibilityService.kt")
target = Path("android/app/src/main/java/com/memory/newapp/automation/MemoryAccessibilityService.kt")
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(source.read_text())

widget = Path("android/app/src/main/java/com/memory/newapp/overlay/FloatingWidgetService.kt")
if widget.exists():
    s = widget.read_text()
    s = s.replace('"Finding Search"', '"Finding Rocket GO"')
    s = s.replace('"Opening Room Search"', '"Waiting for permission"')
    s = s.replace('"Searching Room ID"', '"Waiting for room change"')
    s = s.replace('"Opening matching room"', '"Waiting for room change"')
    s = s.replace('"Room + ID confirmed"', '"Rocket cycle ready"')
    s = s.replace('"Please check the app"', '"Waiting for Rocket GO"')
    s = s.replace('"Set a valid Room ID"', '"Rocket GO not detected"')
    s = s.replace('"AUTO JOIN: ON"', '"ROCKET GO: ON"')
    widget.write_text(s)

main = Path("android/app/src/main/java/com/memory/newapp/MainActivity.kt")
if main.exists():
    s = main.read_text()
    s = s.replace('Auto Join: Search → Room ID → exact result card → room ID confirmation. Keep Accessibility enabled.',
                  'Rocket GO: detect the Rocket GO button → tap OK if permission appears → wait for the next room. Keep Accessibility enabled.')
    s = s.replace('The floating widget controls the shared Hapi/Masti Auto Join flow. It opens Search, enters the saved Room ID, and taps a result only when exactly one large result card is exposed. It reports success only after the same Room ID is visible inside a room.',
                  'The floating widget controls one shared Hapi/Masti Rocket GO flow. It taps an Accessibility-labelled GO control only when its nearby container identifies Rocket, taps an exact OK permission button when shown, then waits for the room to change before repeating.')
    main.write_text(s)

print("Installed shared Rocket GO automation and updated dashboard/widget guidance.")
