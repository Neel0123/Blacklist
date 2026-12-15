package com.memory.newapp.automation

import android.accessibilityservice.AccessibilityService
import android.os.Handler
import android.os.Looper
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.graphics.Rect

/**
 * Shared Hapi/Masti Rocket GO automation.
 * Only taps an accessibility-exposed GO control whose nearby container also
 * exposes a Rocket label, and an exact OK/Okay popup action. No guessed coordinates.
 */
class MemoryAccessibilityService : AccessibilityService() {
    private val prefs by lazy { getSharedPreferences("memory_settings", MODE_PRIVATE) }
    private val handler = Handler(Looper.getMainLooper())
    private var driving = false
    private var actionAt = 0L
    private var beforeActionFingerprint = ""
    private var pendingFingerprint = ""
    private var stableFingerprintCount = 0

    private val drive = object : Runnable {
        override fun run() {
            if (!prefs.getBoolean("automation_enabled", false)) {
                driving = false
                return
            }
            driveRocketAutomation()
            handler.postDelayed(this, 500L)
        }
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        startDriver()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (event == null) return
        val selectedPackage = prefs.getString("active_package", null) ?: return
        val eventPackage = event.packageName?.toString() ?: return
        if (eventPackage == selectedPackage) {
            prefs.edit()
                .putString("last_seen_package", eventPackage)
                .putLong("last_seen_at", System.currentTimeMillis())
                .putBoolean("target_in_foreground", true)
                .putLong("last_target_event_at", System.currentTimeMillis())
                .apply()
            startDriver()
        } else if (event.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) {
            prefs.edit().putBoolean("target_in_foreground", false).apply()
        }
    }

    private fun startDriver() {
        if (!driving && prefs.getBoolean("automation_enabled", false)) {
            driving = true
            handler.removeCallbacks(drive)
            handler.post(drive)
        }
    }

    private fun driveRocketAutomation() {
        val target = prefs.getString("active_package", null) ?: return
        val root = rootInActiveWindow ?: return
        if (root.packageName?.toString() != target) return

        val now = System.currentTimeMillis()
        val stage = prefs.getString("join_stage", "WAIT_ROCKET_GO") ?: "WAIT_ROCKET_GO"
        val rocketDelayMs = prefs.getInt("rocket_delay", 11).coerceIn(1, 300) * 1000L
        val clickDelayMs = prefs.getInt("click_delay", 50).coerceIn(10, 10000).toLong()
        val watchdogMs = prefs.getInt("watchdog_timeout", 120).coerceIn(5, 3600) * 1000L
        val started = prefs.getLong("automation_started_at", now)
        val stageAt = prefs.getLong("join_step_at", started)
        val validStages = setOf("WAIT_ROCKET_GO", "WAIT_PERMISSION_OR_ROOM", "WAIT_ROOM_CHANGE", "WAIT_NEXT_ROCKET", "WATCHDOG_STOP")
        if (stage !in validStages) {
            prefs.edit().putString("join_stage", "WAIT_ROCKET_GO")
                .putLong("automation_started_at", if (started > 0L) started else now)
                .putLong("join_step_at", now).apply()
            return
        }

        if (now - stageAt >= watchdogMs) {
            prefs.edit().putBoolean("automation_enabled", false)
                .putString("join_stage", "WATCHDOG_STOP").apply()
            return
        }

        val fingerprint = screenFingerprint(root)
        when (stage) {
            "WAIT_ROCKET_GO" -> {
                if (now - started < rocketDelayMs) return
                val go = findRocketGo(root) ?: return
                if (click(go, clickDelayMs)) {
                    actionAt = now
                    beforeActionFingerprint = fingerprint
                    pendingFingerprint = ""
                    stableFingerprintCount = 0
                    prefs.edit().putString("join_stage", "WAIT_PERMISSION_OR_ROOM")
                        .putLong("join_step_at", now).putLong("last_automation_click_at", now).apply()
                }
            }

            "WAIT_PERMISSION_OR_ROOM" -> {
                val ok = findExactButton(root, setOf("ok", "okay"))
                if (ok != null && now - stageAt >= 250L && click(ok, clickDelayMs)) {
                    actionAt = now
                    beforeActionFingerprint = fingerprint
                    pendingFingerprint = ""
                    stableFingerprintCount = 0
                    prefs.edit().putString("join_stage", "WAIT_ROOM_CHANGE")
                        .putLong("join_step_at", now).putLong("last_automation_click_at", now).apply()
                    return
                }
                if (now - stageAt >= 1200L && fingerprint != beforeActionFingerprint) {
                    if (confirmChangedScreen(fingerprint)) scheduleNextRocket(now, rocketDelayMs)
                }
            }

            "WAIT_ROOM_CHANGE" -> {
                if (now - stageAt >= 900L && fingerprint != beforeActionFingerprint) {
                    if (confirmChangedScreen(fingerprint)) scheduleNextRocket(now, rocketDelayMs)
                }
            }

            "WAIT_NEXT_ROCKET" -> {
                val nextAt = prefs.getLong("next_rocket_at", now + rocketDelayMs)
                if (now < nextAt) return
                val go = findRocketGo(root) ?: return
                if (click(go, clickDelayMs)) {
                    actionAt = now
                    beforeActionFingerprint = fingerprint
                    pendingFingerprint = ""
                    stableFingerprintCount = 0
                    prefs.edit().putString("join_stage", "WAIT_PERMISSION_OR_ROOM")
                        .putLong("join_step_at", now).putLong("last_automation_click_at", now).apply()
                }
            }

            "WATCHDOG_STOP" -> Unit
            else -> prefs.edit().putString("join_stage", "WAIT_ROCKET_GO")
                .putLong("join_step_at", now).apply()
        }
    }

    private fun scheduleNextRocket(now: Long, delayMs: Long) {
        prefs.edit().putString("join_stage", "WAIT_NEXT_ROCKET")
            .putLong("join_step_at", now)
            .putLong("next_rocket_at", now + delayMs)
            .putBoolean("possible_room_screen", true)
            .apply()
        pendingFingerprint = ""
        stableFingerprintCount = 0
    }

    private fun confirmChangedScreen(fingerprint: String): Boolean {
        if (fingerprint == pendingFingerprint) stableFingerprintCount++
        else {
            pendingFingerprint = fingerprint
            stableFingerprintCount = 1
        }
        return stableFingerprintCount >= 2
    }

    private fun screenFingerprint(root: AccessibilityNodeInfo): String {
        val labels = StringBuilder()
        for (node in allNodes(root)) {
            node.text?.toString()?.let { labels.append('|').append(it.trim().lowercase()) }
            node.contentDescription?.toString()?.let { labels.append('|').append(it.trim().lowercase()) }
            node.viewIdResourceName?.let { labels.append('|').append(it.lowercase()) }
        }
        return labels.toString()
    }

    private fun findRocketGo(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        val nodes = allNodes(root)
        for (node in nodes) {
            if (!node.isVisibleToUser || !isExactGo(node)) continue
            var ancestor: AccessibilityNodeInfo? = node
            repeat(5) {
                val current = ancestor ?: return@repeat
                val text = subtreeLabels(current, 60)
                if (("rocket" in text || "🚀" in text) && current.isClickable) return current
                ancestor = current.parent
            }
            val clickable = clickableAncestor(node)
            if (clickable != null && ("rocket" in subtreeLabels(clickable, 60) || "🚀" in subtreeLabels(clickable, 60))) {
                return clickable
            }
        }
        return null
    }

    private fun isExactGo(node: AccessibilityNodeInfo): Boolean {
        val text = node.text?.toString()?.trim()?.lowercase().orEmpty()
        val desc = node.contentDescription?.toString()?.trim()?.lowercase().orEmpty()
        return text == "go" || desc == "go"
    }

    private fun findExactButton(root: AccessibilityNodeInfo, labels: Set<String>): AccessibilityNodeInfo? {
        for (node in allNodes(root)) {
            if (!node.isVisibleToUser) continue
            val text = node.text?.toString()?.trim()?.lowercase().orEmpty()
            val desc = node.contentDescription?.toString()?.trim()?.lowercase().orEmpty()
            if (text in labels || desc in labels) {
                val clickable = clickableAncestor(node)
                if (clickable != null && clickable.isVisibleToUser) return clickable
            }
        }
        return null
    }

    private fun subtreeLabels(root: AccessibilityNodeInfo, limit: Int): String {
        val out = StringBuilder()
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(root)
        var count = 0
        while (queue.isNotEmpty() && count < limit) {
            val node = queue.removeFirst()
            count++
            node.text?.toString()?.let { out.append(' ').append(it.lowercase()) }
            node.contentDescription?.toString()?.let { out.append(' ').append(it.lowercase()) }
            node.viewIdResourceName?.let { out.append(' ').append(it.lowercase()) }
            for (i in 0 until node.childCount) node.getChild(i)?.let { queue.add(it) }
        }
        return out.toString()
    }

    private fun allNodes(root: AccessibilityNodeInfo): List<AccessibilityNodeInfo> {
        val result = ArrayList<AccessibilityNodeInfo>()
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(root)
        while (queue.isNotEmpty() && result.size < 500) {
            val node = queue.removeFirst()
            result.add(node)
            for (i in 0 until node.childCount) node.getChild(i)?.let { queue.add(it) }
        }
        return result
    }

    private fun clickableAncestor(node: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        var current: AccessibilityNodeInfo? = node
        repeat(6) {
            if (current?.isClickable == true) return current
            current = current?.parent
        }
        return null
    }

    private fun click(node: AccessibilityNodeInfo, delayMs: Long): Boolean {
        val now = System.currentTimeMillis()
        val lastClick = prefs.getLong("last_automation_click_at", 0L)
        if (now - lastClick < delayMs) return false
        return node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
    }

    override fun onInterrupt() {
        handler.removeCallbacks(drive)
        driving = false
        prefs.edit().putBoolean("target_in_foreground", false).apply()
    }

    override fun onDestroy() {
        handler.removeCallbacks(drive)
        super.onDestroy()
    }
}
