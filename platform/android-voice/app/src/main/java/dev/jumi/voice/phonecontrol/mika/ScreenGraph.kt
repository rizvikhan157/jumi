// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section).
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/screen/map/ScreenGraph.kt: package renamed to dev.jumi.voice.phonecontrol.mika, internal Mika imports dropped (now same package), this header added. Adaptation: @Serializable/serializer() codec replaced with hand-written JsonObject encode/decode (same field names/defaults; no plugin, no toolchain upgrade; see ScreenGraphCodec comment). All graph logic (path/mergedWith/commonPrefix) untouched.

package dev.jumi.voice.phonecontrol.mika

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * 一张 App 的屏图：节点 = 结构页，边 = 点击导航。由运行记录确定性重建，`nodes` 键是屏 id。
 */
data class ScreenGraph(val app: String, val nodes: Map<String, ScreenNode>) {
    fun nodes(): List<ScreenNode> = nodes.values.toList()

    /**
     * 从 [from] 屏到 [to] 屏的最短导航序列（BFS，只走换屏的 NAVIGATED 边）。不可达返回 null。
     * 已在 [to] 返回空序列。design D6：相对导航，没完整走过的目标也能拼段。
     */
    fun path(from: String, to: String): List<Transition>? {
        if (from == to) return emptyList()
        if (nodes[from] == null || nodes[to] == null) return null
        data class Step(val node: String, val path: List<Transition>)
        val visited = mutableSetOf(from)
        val queue = ArrayDeque<Step>()
        queue.addLast(Step(from, emptyList()))
        while (queue.isNotEmpty()) {
            val cur = queue.removeFirst()
            val node = nodes[cur.node] ?: continue
            for (t in node.transitions.values) {
                val next = t.to ?: continue // LEFT_APP 没到本图哪屏
                if (next == cur.node) continue // state_changed / none 的边停在原地
                val path = cur.path + t
                if (next == to) return path
                if (visited.add(next)) queue.addLast(Step(next, path))
            }
        }
        return null
    }

    /**
     * 把 [fragment] 按屏 id 并入:同 id 的 anchors/levels/visits/transitions 计数累加、status provisional→confirmed;
     * 新 id 追加(保留它的 status)。不同 App 的片段不并(返回原图,防归错 App)。
     */
    fun mergedWith(fragment: ScreenGraph): ScreenGraph {
        if (fragment.app != app) return this
        val merged = nodes.toMutableMap()
        for ((id, node) in fragment.nodes) {
            merged[id] = merged[id]?.let { mergeNode(it, node) } ?: node
        }
        return copy(nodes = merged)
    }

    companion object {
        /** 两条路的公共前缀长度（按转移边 key 逐条比）。供回放接图裁掉已走过的公共部分（design D6）。 */
        fun commonPrefix(a: List<Transition>, b: List<Transition>): Int {
            var i = 0
            while (i < a.size && i < b.size && a[i].key() == b[i].key()) i++
            return i
        }

        private fun mergeNode(a: ScreenNode, b: ScreenNode): ScreenNode = a.copy(
            anchors = sumCounts(a.anchors, b.anchors),
            levels = sumCounts(a.levels, b.levels),
            visits = a.visits + b.visits,
            transitions = mergeTransitions(a.transitions, b.transitions),
            status = "confirmed",
        )

        private fun sumCounts(a: Map<String, Int>, b: Map<String, Int>): Map<String, Int> {
            if (b.isEmpty()) return a
            val m = a.toMutableMap()
            for ((k, v) in b) m[k] = (m[k] ?: 0) + v
            return m
        }

        private fun mergeTransitions(a: Map<String, Transition>, b: Map<String, Transition>): Map<String, Transition> {
            if (b.isEmpty()) return a
            val m = a.toMutableMap()
            for ((k, t) in b) {
                val prev = m[k]
                m[k] = prev?.let { it.copy(count = it.count + t.count, offTrack = it.offTrack + t.offTrack) } ?: t
            }
            return m
        }
    }
}

object ScreenGraphCodec {
    // Jumi adaptation: upstream used the kotlinx-serialization compiler plugin
    // (Json.encodeToString(ScreenGraph.serializer(), g) / decodeFromString).
    // Jumi pins kotlinc 1.9.24 with the kotlinx-serialization runtime only (no plugin,
    // no toolchain upgrade), so encode/decode below are hand-written with JsonObject
    // builders/parsers using the same field names and defaults as upstream's generated
    // serializer (encodeDefaults = true on encode; ignoreUnknownKeys = true and
    // data-class defaults on decode). Missing required fields (app, nodes, id, action,
    // effect) throw IllegalArgumentException, as upstream throws on missing fields;
    // callers already treat any decode failure as "no graph" (FileScreenMapStore.load).
    fun encode(g: ScreenGraph): String = graphJson(g).toString()

    fun decode(s: String): ScreenGraph {
        val root = Json.parseToJsonElement(s).jsonObject
        val nodesObj = root["nodes"]?.jsonObject ?: throw IllegalArgumentException("missing field: nodes")
        val nodes = linkedMapOf<String, ScreenNode>()
        for ((id, el) in nodesObj) nodes[id] = decodeNode(el.jsonObject)
        return ScreenGraph(root.requiredString("app"), nodes)
    }

    private fun graphJson(g: ScreenGraph): JsonObject = buildJsonObject {
        put("app", JsonPrimitive(g.app))
        put("nodes", buildJsonObject {
            for ((id, node) in g.nodes) put(id, nodeJson(node))
        })
    }

    private fun nodeJson(n: ScreenNode): JsonObject = buildJsonObject {
        put("id", JsonPrimitive(n.id))
        put("app", JsonPrimitive(n.app))
        put("name", JsonPrimitive(n.name))
        put("anchors", intMapJson(n.anchors))
        put("levels", intMapJson(n.levels))
        put("transitions", buildJsonObject {
            for ((k, tr) in n.transitions) put(k, transitionJson(tr))
        })
        put("visits", JsonPrimitive(n.visits))
        put("status", JsonPrimitive(n.status))
    }

    private fun transitionJson(tr: Transition): JsonObject = buildJsonObject {
        put("action", JsonPrimitive(tr.action))
        put("target", tr.target?.let(::JsonPrimitive) ?: JsonNull)
        put("effect", JsonPrimitive(tr.effect.name))
        put("to", tr.to?.let(::JsonPrimitive) ?: JsonNull)
        put("count", JsonPrimitive(tr.count))
        put("offTrack", JsonPrimitive(tr.offTrack))
    }

    private fun intMapJson(m: Map<String, Int>): JsonObject = buildJsonObject {
        for ((k, v) in m) put(k, JsonPrimitive(v))
    }

    private fun decodeNode(o: JsonObject): ScreenNode = ScreenNode(
        id = o.requiredString("id"),
        app = o.requiredString("app"),
        name = o.optString("name", ""),
        anchors = o.optIntMap("anchors"),
        levels = o.optIntMap("levels"),
        transitions = decodeTransitions(o["transitions"]?.jsonObject),
        visits = o.optInt("visits", 0),
        status = o.optString("status", "provisional"),
    )

    private fun decodeTransitions(o: JsonObject?): Map<String, Transition> {
        if (o == null) return emptyMap()
        val out = linkedMapOf<String, Transition>()
        for ((k, el) in o) out[k] = decodeTransition(el.jsonObject)
        return out
    }

    private fun decodeTransition(o: JsonObject): Transition = Transition(
        action = o.requiredString("action"),
        target = o.optNullableString("target"),
        effect = TransitionEffect.valueOf(o.requiredString("effect")),
        to = o.optNullableString("to"),
        count = o.optInt("count", 0),
        offTrack = o.optInt("offTrack", 0),
    )

    private fun JsonObject.requiredString(key: String): String =
        this[key]?.jsonPrimitive?.contentOrNull ?: throw IllegalArgumentException("missing field: $key")

    private fun JsonObject.optString(key: String, default: String): String =
        this[key]?.jsonPrimitive?.contentOrNull ?: default

    private fun JsonObject.optNullableString(key: String): String? =
        this[key]?.jsonPrimitive?.contentOrNull

    private fun JsonObject.optInt(key: String, default: Int): Int {
        val el = this[key] ?: return default
        return el.jsonPrimitive.intOrNull ?: throw IllegalArgumentException("field $key is not an int")
    }

    private fun JsonObject.optIntMap(key: String): Map<String, Int> {
        val obj = this[key]?.jsonObject ?: return emptyMap()
        val out = linkedMapOf<String, Int>()
        for ((k, v) in obj) {
            out[k] = v.jsonPrimitive.intOrNull ?: throw IllegalArgumentException("field $key.$k is not an int")
        }
        return out
    }
}
