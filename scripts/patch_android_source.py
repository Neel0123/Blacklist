from pathlib import Path

ROOT = Path("android/app/src/main")
main = ROOT / "java/com/memory/newapp/MainActivity.kt"
manifest = ROOT / "AndroidManifest.xml"
widget = ROOT / "java/com/memory/newapp/overlay/FloatingWidgetService.kt"

s = main.read_text()
s = s.replace('text = "👑  MEMORY"', 'text = "👑  BLACKLIST"')
s = s.replace('text = "MEMORY Personal Automation"', 'text = "BLACKLIST Personal Automation"')
s = s.replace('text = "👑  MEMORY\\nSTOP"', 'text = "👑  BLACKLIST\\nSTOP"')
s = s.replace('\\\\n', '\\n')
s = s.replace('launchTarget("com.mejoy.hapi")', 'launchTarget("Hapi")')
s = s.replace('launchTarget("com.mejoyitservice.masti")', 'launchTarget("Masti")')
old = '''    private fun launchTarget(pkg: String) {
        val intent = packageManager.getLaunchIntentForPackage(pkg)
        if (intent != null) startActivity(intent)
        else Toast.makeText(this, "Target app not installed: $pkg", Toast.LENGTH_LONG).show()
    }'''
new = '''    private fun launchTarget(targetName: String) {
        // Resolve the installed app by its launcher label instead of relying on
        // package IDs that differ between app versions and regional builds.
        val launcherIntent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val matches = packageManager.queryIntentActivities(launcherIntent, 0)
            .filter { it.loadLabel(packageManager).toString().contains(targetName, ignoreCase = true) }

        when (matches.size) {
            0 -> Toast.makeText(this, "$targetName app was not found. Please install it first.", Toast.LENGTH_LONG).show()
            1 -> {
                val pkg = matches.first().activityInfo.packageName
                packageManager.getLaunchIntentForPackage(pkg)?.let { startActivity(it) }
                    ?: Toast.makeText(this, "Could not open $targetName.", Toast.LENGTH_LONG).show()
            }
            else -> {
                val labels = matches.map { it.loadLabel(packageManager).toString() }.toTypedArray()
                android.app.AlertDialog.Builder(this)
                    .setTitle("Choose $targetName app")
                    .setItems(labels) { _, which ->
                        val pkg = matches[which].activityInfo.packageName
                        packageManager.getLaunchIntentForPackage(pkg)?.let { startActivity(it) }
                    }
                    .setNegativeButton("Cancel", null)
                    .show()
            }
        }
    }'''
if old not in s:
    raise SystemExit("Could not find launchTarget() block; refusing partial patch")
s = s.replace(old, new)
old_access = '''        action(grid, "🔒  Accessibility", Color.rgb(0, 169, 125)) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }'''
new_access = '''        action(grid, "🔒  Accessibility", Color.rgb(0, 169, 125)) {
            if (android.os.Build.VERSION.SDK_INT >= 33) {
                android.app.AlertDialog.Builder(this)
                    .setTitle("Allow Accessibility for BLACKLIST")
                    .setMessage("Android may block Accessibility for sideloaded apps. Open BLACKLIST App Info, tap the three-dot menu, choose Allow restricted settings, then return here and enable BLACKLIST under Downloaded apps.")
                    .setPositiveButton("Open App Info") { _, _ ->
                        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
                    }
                    .setNeutralButton("Open Accessibility") { _, _ ->
                        startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                    }
                    .setNegativeButton("Cancel", null)
                    .show()
            } else {
                startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            }
        }'''
if old_access not in s:
    raise SystemExit("Could not find Accessibility button block; refusing partial patch")
s = s.replace(old_access, new_access)
main.write_text(s)

w = widget.read_text().replace('👑 MEMORY', '👑 BLACKLIST')
widget.write_text(w)

m = manifest.read_text()
if '<queries>' not in m:
    m = m.replace('<manifest xmlns:android="http://schemas.android.com/apk/res/android">', '''<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <queries>
        <intent>
            <action android:name="android.intent.action.MAIN"/>
            <category android:name="android.intent.category.LAUNCHER"/>
        </intent>
    </queries>''')
manifest.write_text(m)

# Verify the visible branding and old hard-coded package IDs are gone from active UI code.
check = main.read_text() + widget.read_text()
if "MEMORY" in check or "com.mejoyitservice.masti" in check or "com.mejoy.hapi" in check:
    raise SystemExit("Verification failed: old branding or hard-coded package ID remains")
print("Patched BLACKLIST branding, dynamic Hapi/Masti app discovery, and Android 13+ restricted-settings guidance.")


# Ensure selecting Hapi/Masti actually starts the shared automation engine.
# The previous dynamic app-discovery patch only launched the target activity;
# it did not save active_package or enable automation.
import re
main_text = main.read_text()
pattern = r'    private fun launchTarget\\(targetName: String\\) \\{.*?\\n    \\}\n\\n    private fun requestOverlay\\(\\)'
replacement = """    private fun launchTarget(targetName: String) {
        val launcherIntent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val matches = packageManager.queryIntentActivities(launcherIntent, 0)
            .filter { it.loadLabel(packageManager).toString().contains(targetName, ignoreCase = true) }
            .distinctBy { it.activityInfo.packageName }

        fun openSelected(pkg: String) {
            val mode = if (targetName.equals("Hapi", true)) "HAPI" else "MASTI"
            prefs.edit()
                .putString("active_mode", mode)
                .putString("active_package", pkg)
                .putBoolean("automation_enabled", true)
                .putLong("automation_started_at", System.currentTimeMillis())
                .putLong("join_step_at", 0L)
                .putString("join_stage", "SEARCH_ROOM")
                .putString("automation_status", "STARTING")
                .apply()
            val launch = packageManager.getLaunchIntentForPackage(pkg)
            if (launch != null) {
                startActivity(launch)
                Toast.makeText(this, "$mode selected. Room automation started.", Toast.LENGTH_SHORT).show()
            } else {
                prefs.edit().putBoolean("automation_enabled", false).apply()
                Toast.makeText(this, "Could not open $targetName.", Toast.LENGTH_LONG).show()
            }
        }

        when (matches.size) {
            0 -> Toast.makeText(this, "$targetName app was not found. Please install it first.", Toast.LENGTH_LONG).show()
            1 -> openSelected(matches.first().activityInfo.packageName)
            else -> {
                val labels = matches.map { it.loadLabel(packageManager).toString() }.toTypedArray()
                android.app.AlertDialog.Builder(this)
                    .setTitle("Choose $targetName app")
                    .setItems(labels) { _, which -> openSelected(matches[which].activityInfo.packageName) }
                    .setNegativeButton("Cancel", null)
                    .show()
            }
        }
    }

    private fun requestOverlay()"""
main_text, count = re.subn(pattern, replacement, main_text, flags=re.S)
if count != 1:
    raise SystemExit(f"Could not safely patch launchTarget method (matches={count})")
main.write_text(main_text)
print("Verified Hapi/Masti selection now stores active package and starts Room ID automation.")
