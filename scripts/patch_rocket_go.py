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


# Replace the legacy STOP-only overlay with a real automation toggle.
widget.write_text('''package com.memory.newapp.overlay

import android.app.Service
import android.content.Intent
import android.graphics.PixelFormat
import android.os.IBinder
import android.view.Gravity
import android.view.WindowManager
import android.widget.TextView
import android.graphics.Color
import android.graphics.Typeface
import android.view.WindowManager.LayoutParams

class FloatingWidgetService : Service() {
    private var windowManager: WindowManager? = null
    private var widget: TextView? = null
    private val prefs by lazy { getSharedPreferences("memory_settings", MODE_PRIVATE) }

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        widget = TextView(this).apply {
            textSize = 13f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.WHITE)
            setPadding(22, 16, 22, 16)
            gravity = Gravity.CENTER
            refreshLabel(this)
            setOnClickListener {
                val enable = !prefs.getBoolean("automation_enabled", false)
                val edit = prefs.edit().putBoolean("automation_enabled", enable)
                if (enable) edit.putLong("automation_started_at", System.currentTimeMillis())
                    .putLong("join_step_at", 0L).putString("join_stage", "SEARCH_ROOM")
                    .putString("automation_status", "RESUMING")
                edit.apply()
                refreshLabel(this)
            }
            setOnLongClickListener {
                prefs.edit().putBoolean("automation_enabled", false)
                    .putString("automation_status", "STOPPED_BY_USER").apply()
                stopSelf()
                true
            }
        }
        val type = if (android.os.Build.VERSION.SDK_INT >= 26)
            LayoutParams.TYPE_APPLICATION_OVERLAY else LayoutParams.TYPE_PHONE
        val params = LayoutParams(
            LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, type,
            LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT
        ).apply { gravity = Gravity.TOP or Gravity.END; x = 18; y = 180 }
        windowManager?.addView(widget, params)
    }

    private fun refreshLabel(view: TextView) {
        val enabled = prefs.getBoolean("automation_enabled", false)
        val mode = prefs.getString("active_mode", "NO PROFILE") ?: "NO PROFILE"
        val stage = prefs.getString("join_stage", "IDLE") ?: "IDLE"
        view.text = "BLACKLIST · $mode\\n" +
            (if (enabled) "AUTO JOIN: ON" else "AUTO JOIN: PAUSED") +
            "\\n$stage\\nTap: Start/Pause · Hold: Close"
        view.setBackgroundColor(if (enabled) Color.rgb(0, 115, 75) else Color.rgb(0, 85, 125))
    }

    override fun onDestroy() {
        widget?.let { windowManager?.removeView(it) }
        widget = null
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
''')
print("Installed working floating automation toggle.")
