#include <jni.h>
#include <string>

extern "C" JNIEXPORT jstring JNICALL
Java_com_noteweave_app_jni_NativeBridge_transcribeAudio(
        JNIEnv* env,
        jobject /* this */,
        jstring model_path,
        jstring audio_path) {
    
    // Stub implementation indicating Whisper cross-compilation target.
    // In final device builds, this links against libwhisper.a and parses audio bytes.
    std::string mock_transcript = "[Mock Offline Transcript] Let's finalize packaging rules.";
    return env->NewStringUTF(mock_transcript.c_str());
}

extern "C" JNIEXPORT jstring JNICALL
Java_com_noteweave_app_jni_NativeBridge_generateChatResponse(
        JNIEnv* env,
        jobject /* this */,
        jstring model_path,
        jstring prompt_json) {
    
    // Stub implementation indicating Llama cross-compilation target.
    // In final device builds, this compiles llama.cpp structures and executes GGUF inference.
    std::string mock_llm_response = "[Mock Grounded Response] NoteWeave is an offline local first notes editor.";
    return env->NewStringUTF(mock_llm_response.c_str());
}
