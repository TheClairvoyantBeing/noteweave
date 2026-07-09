package com.noteweave.app.jni

object NativeBridge {
    init {
        System.loadLibrary("noteweave_native")
    }

    /**
     * Calls the whisper.cpp runtime to transcribe audio offline.
     */
    external fun transcribeAudio(modelPath: String, audioPath: String): String

    /**
     * Calls the llama.cpp runtime to generate a text chat completion offline.
     */
    external fun generateChatResponse(modelPath: String, promptJson: String): String
}
