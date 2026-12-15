from pathlib import Path
p=Path("android/app/src/main/java/com/memory/newapp/automation/MemoryAccessibilityService.kt")
s=p.read_text()
start=s.index('            "SEARCH_ROOM" -> {')
end=s.index('\n            "WAIT_ROOM" -> {', start)
new='''            "SEARCH_ROOM" -> {
                // Prefer an EditText whose own hint/label or surrounding controls
                // identify it as a room search field. Do not type into login/chat fields.
                val roomField = nodes.asSequence()
                    .filter { it.isVisibleToUser && (it.isEditable || it.className?.toString()?.contains("EditText", true) == true) }
                    .sortedByDescending { searchFieldScore(it, nodes) }
                    .firstOrNull { searchFieldScore(it, nodes) > 0 }

                if (roomField != null) {
                    val current = roomField.text?.toString()?.trim().orEmpty()
                    if (current != roomId) {
                        roomField.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
                        val args = android.os.Bundle().apply {
                            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, roomId)
                        }
                        if (!roomField.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)) {
                            setStatus("ROOM_ID_FIELD_NOT_WRITABLE")
                            return
                        }
                        prefs.edit().putLong("join_step_at", now).apply()
                        return
                    }

                    val search = findButton(nodes, setOf(
                        "search", "find", "go", "search room", "search by id", "find room",
                        "সার্চ", "খুঁজুন", "রুম খুঁজুন", "खोजें", "रूम खोजें"
                    ))
                    if (search != null && safeClick(search, clickDelay, now)) {
                        move("WAIT_SEARCH_RESULTS", now)
                    } else if (android.os.Build.VERSION.SDK_INT >= 30 &&
                        roomField.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.id)) {
                        move("WAIT_SEARCH_RESULTS", now)
                    } else {
                        setStatus("ROOM_ID_ENTERED_WAITING_FOR_SEARCH_CONTROL")
                    }
                    return
                }

                // On the app landing page, open its clearly labelled Search control.
                val searchControl = findButton(nodes, setOf(
                    "search", "find", "search room", "find room", "সার্চ", "খুঁজুন", "রুম খুঁজুন", "खोजें"
                ))
                if (searchControl != null && safeClick(searchControl, clickDelay, now)) {
                    move("WAIT_SEARCH_FIELD", now)
                } else {
                    setStatus("ROOM_SEARCH_CONTROL_NOT_FOUND")
                }
            }

            "WAIT_SEARCH_FIELD" -> {
                val fieldReady = nodes.any {
                    it.isVisibleToUser && (it.isEditable || it.className?.toString()?.contains("EditText", true) == true) &&
                        searchFieldScore(it, nodes) > 0
                }
                if (fieldReady) move("SEARCH_ROOM", now)
                else if (now - stageAt > 15000L) {
                    setStatus("ROOM_SEARCH_FIELD_NOT_FOUND")
                    move("SEARCH_ROOM", now)
                }
            }

            "WAIT_SEARCH_RESULTS" -> {
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                val result = nodes.firstOrNull { isRoomIdMatch(nodeText(it), roomId) }
                if (result != null) {
                    val clickable = clickableAncestor(result)
                    if (clickable != null && safeClick(clickable, clickDelay, now)) {
                        move("WAIT_ROOM", now)
                    } else {
                        setStatus("ROOM_RESULT_FOUND_BUT_NOT_CLICKABLE")
                    }
                } else {
                    val labels = nodes.joinToString(" ") { nodeText(it).lowercase() }
                    if (listOf("no result", "no room", "not found", "কোনো রুম", "नहीं मिला").any { it in labels }) {
                        setStatus("ROOM_ID_NO_MATCH")
                    }
                    // Search pages sometimes need a moment to render results.
                    // Retry only while the search field remains visible.
                    if (now - stageAt > 12000L && hasSearchInput(nodes)) {
                        move("SEARCH_ROOM", now)
                    } else if (now - stageAt > watchdog) {
                        move("SEARCH_ROOM", now)
                    }
                }
            }
'''
s=s[:start]+new+s[end:]
start=s.index('    private fun isRoomSearchField(')
end=s.index('\n    private fun hasSearchInput', start)
new='''    private fun searchFieldScore(node: AccessibilityNodeInfo, all: List<AccessibilityNodeInfo>): Int {
        val own = listOf(node.hintText?.toString(), node.text?.toString(), node.contentDescription?.toString())
            .filterNotNull().joinToString(" ").lowercase()
        val page = all.joinToString(" ") { nodeText(it).lowercase() }
        var score = 0
        if (listOf("room id", "room", "search", "find room", "রুম", "আইডি", "रूम", "खोज").any { it in own }) score += 3
        if (listOf("room", "search", "find", "রুম", "সার্চ", "खोज").any { it in page }) score += 1
        return score
    }

    private fun isRoomIdMatch(text: String, roomId: String): Boolean {
        val candidate = text.trim().replace(Regex("\\\\s+"), " ")
        if (candidate.equals(roomId, ignoreCase = true)) return true
        // Accept common result labels such as "Room ID: 12345", but not a
        // substring embedded in a longer unrelated number or identifier.
        val escaped = Regex.escape(roomId)
        return Regex("(?i)(^|[^A-Za-z0-9])$escaped([^A-Za-z0-9]|$)").containsMatchIn(candidate)
    }
'''
s=s[:start]+new+s[end:]
old='''    private fun isRoomLoaded(all: List<AccessibilityNodeInfo>, roomId: String): Boolean {
        val labels = all.joinToString(" ") { nodeText(it) }.lowercase()
        return roomId.lowercase() in labels || ("leave" in labels && ("mic" in labels || "seat" in labels || "room" in labels))
    }'''
new='''    private fun isRoomLoaded(all: List<AccessibilityNodeInfo>, roomId: String): Boolean {
        val labels = all.joinToString(" ") { nodeText(it) }.lowercase()
        val roomControlsVisible = listOf("leave", "mic", "seat", "speaker", "room settings", "রুম ছাড়ুন")
            .any { it in labels }
        return roomControlsVisible && (roomId.lowercase() in labels ||
            listOf("mic", "seat", "speaker", "room settings", "রুম ছাড়ুন").any { it in labels })
    }'''
if old not in s: raise SystemExit('room loaded helper not found')
s=s.replace(old,new)
p.write_text(s)
print('Patched Target Room ID search, exact result matching, and room-entry confirmation.')


# Final video-driven corrections: icon-only search, room-page recognition,
# reliable Rocket GO/OK/navigation loop, and Accessibility interruption recovery.
service = p.read_text()

old = '''                val searchControl = findButton(nodes, setOf(
                    "search", "find", "search room", "find room", "সার্চ", "খুঁজুন", "রুম খুঁজুন", "खोजें"
                ))'''
new = '''                // Hapi/Masti landing screens often show only a magnifying-glass icon.
                // findSearchControl also checks content descriptions and Android view IDs.
                val searchControl = findSearchControl(nodes) ?: findButton(nodes, setOf(
                    "search", "find", "search room", "find room", "সার্চ", "খুঁজুন", "রুম খুঁজুন", "खोजें"
                ))'''
if old not in service:
    raise SystemExit("Could not find SEARCH_ROOM landing-page search block")
service = service.replace(old, new, 1)

old = '''    private fun isRoomLoaded(all: List<AccessibilityNodeInfo>, roomId: String): Boolean {
        val labels = all.joinToString(" ") { nodeText(it) }.lowercase()
        val roomControlsVisible = listOf("leave", "mic", "seat", "speaker", "room settings", "রুম ছাড়ুন")
            .any { it in labels }
        return roomControlsVisible && (roomId.lowercase() in labels ||
            listOf("mic", "seat", "speaker", "room settings", "রুম ছাড়ুন").any { it in labels })
    }'''
new = '''    private fun isRoomLoaded(all: List<AccessibilityNodeInfo>, roomId: String): Boolean {
        val labels = all.joinToString(" ") { nodeText(it) }.lowercase()
        val roomControlsVisible = listOf("leave", "mic", "seat", "speaker", "room settings", "রুম ছাড়ুন")
            .any { it in labels }
        // In the supplied Masti recording the seat controls are exposed as No.1 ... No.8,
        // not as the word "mic". Recognize that real room layout as well.
        val seatVisible = Regex("(?i)\\\\bno\\\\.?\\\\s*[1-9]\\\\b").containsMatchIn(labels) ||
            Regex("(?i)\\\\bseat\\\\s*[1-9]\\\\b").containsMatchIn(labels)
        val roomIdVisible = roomId.isNotBlank() && roomId.lowercase() in labels
        // After Rocket GO the next room has a different Room ID, so its visible
        // numbered microphone seats are sufficient to confirm the new room page.
        return roomControlsVisible || seatVisible
    }'''
if old not in service:
    raise SystemExit("Could not find isRoomLoaded helper")
service = service.replace(old, new, 1)

old = '''            "WAIT_ROOM" -> {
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
            }'''
new = '''            "WAIT_ROOM" -> {
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                if (isRoomLoaded(nodes, roomId)) move("WAIT_ROCKET_GO", now)
                else if (now - stageAt > watchdog) move("SEARCH_ROOM", now)
            }

            "WAIT_ROCKET_GO" -> {
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                val go = findRocketGo(root, nodes, roomId) ?: return
                if (safeClick(go, clickDelay, now)) {
                    prefs.edit().putString("rocket_before_fingerprint", fingerprint).apply()
                    move("WAIT_PERMISSION_OR_LAUNCH", now)
                }
            }

            "WAIT_PERMISSION_OR_LAUNCH", "WAIT_NEXT_PAGE" -> {
                // The observed flow is Rocket GO -> optional permission popup -> OK
                // -> next room/page. Do not depend on animation text being accessible.
                val ok = findButton(nodes, setOf("ok", "okay", "allow", "continue", "ঠিক আছে", "अनुमति दें"))
                if (ok != null && now - stageAt >= 200L && safeClick(ok, clickDelay, now)) {
                    move("WAIT_NEXT_PAGE", now)
                    return
                }
                dismissUnneededPopup(nodes, clickDelay, now)?.let { return }
                val before = prefs.getString("rocket_before_fingerprint", "") ?: ""
                if (before.isNotEmpty() && fingerprint != before && isRoomLoaded(nodes, roomId)) {
                    // Start the configured Rocket Delay only after the next room/page is visible.
                    beginCountdown(now, rocketDelay)
                } else if (now - stageAt > watchdog) {
                    setStatus("ROCKET_NEXT_PAGE_NOT_DETECTED")
                    move("WAIT_ROCKET_GO", now)
                }
            }

            "WAIT_ROCKET_LAUNCH" -> move("WAIT_NEXT_PAGE", now)'''
if old not in service:
    raise SystemExit("Could not find Rocket GO/permission state-machine block")
service = service.replace(old, new, 1)

old = '''    private fun findRocketGo(root: AccessibilityNodeInfo, all: List<AccessibilityNodeInfo>): AccessibilityNodeInfo? {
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
    }'''
new = '''    private fun findRocketGo(
        root: AccessibilityNodeInfo,
        all: List<AccessibilityNodeInfo>,
        roomId: String
    ): AccessibilityNodeInfo? {
        // The recording shows a rocket graphic with a nearby GO label. Some app builds
        // expose only "GO" to Accessibility and omit the rocket image description.
        // In that case accept GO only after the voice-room layout has been confirmed.
        val confirmedRoom = isRoomLoaded(all, roomId)
        if (!confirmedRoom) return null
        for (node in all) {
            if (!node.isVisibleToUser || nodeText(node).trim().equals("go", ignoreCase = true).not()) continue
            val clickable = clickableAncestor(node) ?: continue
            val labels = subtreeText(clickable)
            if ("rocket" in labels || "🚀" in labels || "রকেট" in labels || confirmedRoom) return clickable
        }
        return null
    }'''
if old not in service:
    raise SystemExit("Could not find findRocketGo helper")
service = service.replace(old, new, 1)

old = '''    override fun onInterrupt() {
        handler.removeCallbacks(loop)
        running = false
        prefs.edit().putBoolean("target_in_foreground", false).apply()
    }'''
new = '''    override fun onInterrupt() {
        // Android may briefly interrupt Accessibility without disabling the service.
        // Keep the driver alive so the automation does not silently stop mid-session.
        prefs.edit().putBoolean("target_in_foreground", false).apply()
        if (!running) startLoop()
    }'''
if old not in service:
    raise SystemExit("Could not find onInterrupt handler")
service = service.replace(old, new, 1)

p.write_text(service)
print("Applied video-driven icon-search, room-seat detection, Rocket GO/OK/page-change loop, and interruption recovery.")
