package com.memory.newapp.automation

import android.view.accessibility.AccessibilityEvent
import android.accessibilityservice.AccessibilityService
import android.os.Handler
import android.os.Looper
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Toast
import java.util.ArrayDeque

/**
 * One shared Hapi/Masti flow:
 * search saved Room ID -> enter matching room -> Rocket GO -> permission OK ->
 * wait for launch -> countdown -> repeat. Only labelled Accessibility controls
 * are activated; no blind screen coordinates are used.
 */
class MemoryAccessibilityService : AccessibilityService() {
    private val prefs by lazy { getSharedPreferences("memory_settings", MODE_PRIVATE) }
    private val handler = Handler(Looper.getMainLooper())
    private var running = false
    private var lastFingerprint = ""
    private var stableFrames = 0

    private val loop = object : Runnable {
        override fun run() {
            // Keep the driver alive while paused so the floating widget can
            // resume automation without waiting for a fresh app-window event.
            if (prefs.getBoolean("automation_enabled", false)) {
                try { tick() } catch (_: Exception) { /* retry on next cycle */ }
            }
            handler.postDelayed(this, 450L)
        }
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        startLoop()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (event == null) return
        val selected = prefs.getString("active_package", null) ?: return
        val pkg = event.packageName?.toString() ?: return
        if (pkg == selected) {
            prefs.edit().putBoolean("target_in_foreground", true)
                .putLong("last_target_event_at", System.currentTimeMillis()).apply()
            startLoop()
        } else if (event.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) {
            prefs.edit().putBoolean("target_in_foreground", false).apply()
        }
    }

    private fun startLoop() {
        if (!running) {
            running = true
            handler.removeCallbacks(loop)
            handler.post(loop)
        }
    }

    private fun tick() {
        val target = prefs.getString("active_package", null) ?: return
        val root = rootInActiveWindow ?: return
        if (root.packageName?.toString() != target) return
        val now = System.currentTimeMillis()
        val roomId = prefs.getString("room_id", "")?.trim().orEmpty()
        val rocketDelay = prefs.getInt("rocket_delay", 11).coerceIn(1, 300) * 1000L
        val clickDelay = prefs.getInt("click_delay", 50).coerceIn(10, 10000).toLong()
        val watchdog = prefs.getInt("watchdog_timeout", 120).coerceIn(5, 3600) * 1000L
        var stage = prefs.getString("join_stage", "") ?: ""
        var stageAt = prefs.getLong("join_step_at", 0L)

        if (roomId.isBlank()) {
            setStatus("ROOM_ID_REQUIRED")
            return
        }
        // MainActivity and the floating widget initialize the legacy stage
        // WAIT_HOME. Normalize it before entering this newer shared state machine;
        // otherwise no when-branch runs and automation remains idle forever.
        if (stage.isBlank() || stage == "WATCHDOG_STOP" || stage == "WAIT_HOME") {
            stage = "SEARCH_ROOM"
            stageAt = now
            prefs.edit().putString("join_stage", stage).putLong("join_step_at", now)
                .putLong("automation_started_at", now).apply()
        }
        if (now - stageAt > watchdog && stage !in setOf("COUNTDOWN", "WAIT_NEXT_ROCKET")) {
            prefs.edit().putString("join_stage", "SEARCH_ROOM").putLong("join_step_at", now).apply()
            stage = "SEARCH_ROOM"
        }

        val nodes = nodes(root)
        val fingerprint = fingerprint(nodes)
        when (stage) {
            "SEARCH_ROOM" -> {
                val roomField = nodes.firstOrNull {
                    it.isVisibleToUser && (it.className?.toString()?.contains("EditText") == true ||
                        it.isEditable) && isRoomSearchField(it, nodes)
                }
                if (roomField != null) {
                    val current = roomField.text?.toString()?.trim().orEmpty()
                    if (current != roomId) {
                        roomField.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
                        val args = android.os.Bundle().apply {
                            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, roomId)
                        }
                        if (roomField.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)) {
                            prefs.edit().putLong("join_step_at", now).apply()
                            return
                        }
                    }
                    val search = findSearchControl(nodes)
                    if (search != null && safeClick(search, clickDelay, now)) {
                        move("WAIT_SEARCH_RESULTS", now)
                    } else if (android.os.Build.VERSION.SDK_INT >= 30 &&
                        roomField.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.id)) {
                        move("WAIT_SEARCH_RESULTS", now)
                    }
                    return
                }
                // If the app is on its home screen, open the Search page first.
                // The prior version only looked for an EditText and never navigated
                // to Search, so it could sit idle on the home page indefinitely.
                val searchControl = findSearchControl(nodes)
                if (searchControl != null && safeClick(searchControl, clickDelay, now)) {
                    move("WAIT_SEARCH_FIELD", now)
                    return
                }
                // Some app versions open directly on the search screen with no labelled hint.
                val anyInput = nodes.firstOrNull { it.isVisibleToUser && it.isEditable }
                if (anyInput != null) {
                    val args = android.os.Bundle().apply {
                        putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, roomId)
                    }
                    anyInput.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
                    if (anyInput.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)) {
                        val search = findSearchControl(nodes)
                        if (search != null && safeClick(search, clickDelay, now)) move("WAIT_SEARCH_RESULTS", now)
                        else if (android.os.Build.VERSION.SDK_INT >= 30 &&
                            anyInput.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.id))
                            move("WAIT_SEARCH_RESULTS", now)
                    }
                }
            }

            "WAIT_SEARCH_FIELD" -> {
                val fieldReady = nodes.any { it.isVisibleToUser && it.isEditable }
                if (fieldReady) move("SEARCH_ROOM", now)
                else if (now - stageAt > 15000L) move("SEARCH_ROOM", now)
            }

            "WAIT_SEARCH_RESULTS" -> {
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                val result = nodes.firstOrNull { nodeText(it).equals(roomId, true) }
                if (result != null) {
                    val clickable = clickableAncestor(result)
                    if (clickable != null && safeClick(clickable, clickDelay, now)) move("WAIT_ROOM", now)
                } else if (now - stageAt > 8000L && hasSearchInput(nodes)) {
                    move("SEARCH_ROOM", now)
                }
            }

            "WAIT_ROOM" -> {
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                if (findRocketGo(root, nodes) != null) move("WAIT_ROCKET_GO", now)
                else if (isRoomLoaded(nodes, roomId)) move("WAIT_ROCKET_GO", now)
                else if (now - stageAt > watchdog) move("SEARCH_ROOM", now)
            }

            "WAIT_ROCKET_GO" -> {
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                val go = findRocketGo(root, nodes) ?: return
                if (safeClick(go, clickDelay, now)) move("WAIT_PERMISSION_OR_LAUNCH", now)
            }

            "WAIT_PERMISSION_OR_LAUNCH" -> {
                val ok = findButton(nodes, setOf("ok", "okay", "allow", "continue", "ঠিক আছে", "अनुमति दें"))
                if (ok != null && now - stageAt >= 200L && safeClick(ok, clickDelay, now)) {
                    move("WAIT_ROCKET_LAUNCH", now)
                    return
                }
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                if (rocketLaunched(nodes)) beginCountdown(now, rocketDelay)
                else if (now - stageAt > watchdog) move("WAIT_ROCKET_GO", now)
            }

            "WAIT_ROCKET_LAUNCH" -> {
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                if (rocketLaunched(nodes)) beginCountdown(now, rocketDelay)
                else if (now - stageAt > watchdog) move("WAIT_ROCKET_GO", now)
            }

            "COUNTDOWN", "WAIT_NEXT_ROCKET" -> {
                val launchAt = prefs.getLong("next_rocket_at", now + rocketDelay)
                if (now >= launchAt) move("WAIT_ROCKET_GO", now)
            }
        }
    }

    private fun beginCountdown(now: Long, delay: Long) {
        prefs.edit().putString("join_stage", "COUNTDOWN").putLong("join_step_at", now)
            .putLong("next_rocket_at", now + delay).putLong("rocket_launch_at", now).apply()
        setStatus("ROCKET_LAUNCHED_COUNTDOWN")
    }

    private fun move(stage: String, now: Long) {
        prefs.edit().putString("join_stage", stage).putLong("join_step_at", now).apply()
        setStatus(stage)
    }

    private fun setStatus(value: String) { prefs.edit().putString("automation_status", value).apply() }

    private fun isRoomSearchField(node: AccessibilityNodeInfo, all: List<AccessibilityNodeInfo>): Boolean {
        val hint = listOf(node.hintText?.toString(), node.text?.toString(), node.contentDescription?.toString())
            .filterNotNull().joinToString(" ").lowercase()
        val page = all.joinToString(" ") { nodeText(it).lowercase() }
        val viewId = node.viewIdResourceName?.lowercase().orEmpty()
        return listOf("room", "id", "search", "রুম", "আইডি").any { it in hint || it in page || it in viewId }
    }

    private fun hasSearchInput(all: List<AccessibilityNodeInfo>) =
        all.any { it.isVisibleToUser && it.isEditable }

    private fun isRoomLoaded(all: List<AccessibilityNodeInfo>, roomId: String): Boolean {
        val labels = all.joinToString(" ") { nodeText(it) }.lowercase()
        return roomId.lowercase() in labels || ("leave" in labels && ("mic" in labels || "seat" in labels || "room" in labels))
    }

    private fun rocketLaunched(all: List<AccessibilityNodeInfo>): Boolean {
        val labels = all.joinToString(" ") { nodeText(it).lowercase() }
        return listOf("rocket launched", "rocket launch", "launched", "launch successful", "রকেট লঞ্চ", "🚀✓")
            .any { it in labels }
    }

    private fun findRocketGo(root: AccessibilityNodeInfo, all: List<AccessibilityNodeInfo>): AccessibilityNodeInfo? {
        for (node in all) {
            if (!node.isVisibleToUser || nodeText(node).trim().lowercase() != "go") continue
            var parent: AccessibilityNodeInfo? = node
            repeat(5) {
                val p = parent ?: return@repeat
                val labels = subtreeText(p)
                if (("rocket" in labels || "🚀" in labels || "রকেট" in labels) && p.isClickable) return p
                parent = p.parent
            }
            val clickable = clickableAncestor(node)
            if (clickable != null && ("rocket" in subtreeText(clickable) || "🚀" in subtreeText(clickable) || "রকেট" in subtreeText(clickable))) return clickable
        }
        return null
    }


    /** Find both labelled Search controls and icon-only Search buttons exposed by Android. */
    private fun findSearchControl(all: List<AccessibilityNodeInfo>): AccessibilityNodeInfo? {
        val keys = listOf("search", "find", "room_search", "iv_search", "btn_search", "img_search", "ic_search", "search_icon", "সার্চ", "খুঁজুন", "खोजें")
        for (node in all) {
            if (!node.isVisibleToUser || node.isEditable) continue
            val text = nodeText(node).lowercase()
            val viewId = node.viewIdResourceName?.lowercase().orEmpty()
            val matched = keys.any { key -> key in text || key in viewId }
            if (!matched) continue
            val clickable = clickableAncestor(node)
            if (clickable != null) return clickable
        }
        return null
    }

    private fun findButton(all: List<AccessibilityNodeInfo>, labels: Set<String>): AccessibilityNodeInfo? {
        for (node in all) {
            if (!node.isVisibleToUser) continue
            if (nodeText(node).trim().lowercase() in labels) {
                val clickable = clickableAncestor(node)
                if (clickable != null) return clickable
            }
        }
        return null
    }

    /** Dismiss only clearly non-destructive popup controls, never arbitrary buttons. */
    private fun dismissUnneededPopup(all: List<AccessibilityNodeInfo>, delay: Long, now: Long): Boolean {
        val dismissLabels = setOf("close", "dismiss", "not now", "later", "skip", "cancel", "×", "x", "বন্ধ", "পরে", "छोड़ें")
        val popup = all.any { nodeText(it).lowercase().let { t -> "popup" in t || "announcement" in t || "notice" in t || "বিজ্ঞপ্তি" in t } }
        if (!popup) return false
        val button = findButton(all, dismissLabels) ?: return false
        return safeClick(button, delay, now)
    }

    private fun safeClick(node: AccessibilityNodeInfo, delay: Long, now: Long): Boolean {
        val last = prefs.getLong("last_automation_click_at", 0L)
        if (now - last < delay) return false
        val ok = node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
        if (ok) prefs.edit().putLong("last_automation_click_at", now).apply()
        return ok
    }

    private fun nodeText(n: AccessibilityNodeInfo): String =
        listOf(n.text?.toString(), n.contentDescription?.toString(), n.hintText?.toString())
            .filterNotNull().joinToString(" ").trim()

    private fun nodes(root: AccessibilityNodeInfo): List<AccessibilityNodeInfo> {
        val out = ArrayList<AccessibilityNodeInfo>()
        val q = ArrayDeque<AccessibilityNodeInfo>()
        q.add(root)
        while (q.isNotEmpty() && out.size < 600) {
            val n = q.removeFirst()
            out.add(n)
            for (i in 0 until n.childCount) n.getChild(i)?.let { q.add(it) }
        }
        return out
    }

    private fun subtreeText(root: AccessibilityNodeInfo): String {
        return nodes(root).take(80).joinToString(" ") { nodeText(it).lowercase() }
    }

    private fun clickableAncestor(node: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        var current: AccessibilityNodeInfo? = node
        repeat(7) {
            if (current?.isClickable == true) return current
            current = current?.parent
        }
        return null
    }

    private fun fingerprint(all: List<AccessibilityNodeInfo>) = all.joinToString("|") { nodeText(it).lowercase() }

    override fun onInterrupt() {
        handler.removeCallbacks(loop)
        running = false
        prefs.edit().putBoolean("target_in_foreground", false).apply()
    }

    override fun onDestroy() {
        handler.removeCallbacks(loop)
        super.onDestroy()
    }
}
