from pathlib import Path
source = Path("scripts/MemoryAccessibilityService.kt")
target = Path("android/app/src/main/java/com/memory/newapp/automation/MemoryAccessibilityService.kt")
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(source.read_text())
print("Installed shared Rocket GO automation for Hapi and Masti.")
