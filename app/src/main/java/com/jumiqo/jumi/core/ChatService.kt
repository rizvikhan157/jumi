package com.jumiqo.jumi.core

// ChatService Beast - User -> AgentCore -> ToolGate -> Memory -> Response
// Every answer must have proof: file, link, log, or screenshot.

data class ChatMessage(val id: String, val role: String, val text: String, val proof: String = "")

object ChatService {
    private val history = mutableListOf<ChatMessage>()
    private var counter = 0

    fun send(userText: String): ChatMessage {
        counter++
        val userMsg = ChatMessage("u$counter", "user", userText)
        history.add(userMsg)
        val agent = AgentCore.run(userText)
        val reply = if (agent.isSuccess) agent.output else agent.output + " - Abar try kortesi, alternative path."
        val botMsg = ChatMessage("b$counter", "jumi", reply, agent.proof)
        history.add(botMsg)
        Logger.info("Chat: $userText -> $reply")
        return botMsg
    }

    fun getHistory(): List<ChatMessage> = history.toList()
    fun clear() { history.clear() }
}
