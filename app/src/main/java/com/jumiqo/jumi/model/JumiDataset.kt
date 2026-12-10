package com.jumiqo.jumi.model

// JumiDataset Beast - Jumi-1 fine-tune data structure, Days 16-55
// Bangla, English, Banglish, no fine-tune now, only structure

data class DatasetItem(val prompt: String, val answer: String, val lang: String)

object JumiDataset {
    private val items = mutableListOf<DatasetItem>()
    fun add(prompt: String, answer: String, lang: String = "Bangla"): DatasetItem {
        val d = DatasetItem(prompt, answer, lang)
        items.add(d)
        return d
    }
    fun count(): Int = items.size
    fun list(): List<DatasetItem> = items.toList()
    fun status(): String = "Dataset ready, count=${items.size}, fine-tune Days 16-55"
}
