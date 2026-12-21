import React, { useState, useEffect, useRef } from "react";

export default function ChatPane({ getApiUrl, notes, onSelectNote, onError }) {
  const [chatInput, setChatInput] = useState("");
  const [chatHistory, setChatHistory] = useState([
    {
      role: "assistant",
      content: "Hello! Ask me any question, and I will ground my answers using your notes context.",
      sourceNoteIds: []
    }
  ]);
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatHistory, chatLoading]);

  const getNoteTitle = (noteId) => {
    const matched = notes.find((n) => n.id === noteId);
    return matched ? matched.title || "Untitled Note" : "Deleted Note";
  };

  const handleCitationClick = (noteId) => {
    const matched = notes.find((n) => n.id === noteId);
    if (matched) {
      onSelectNote(matched);
    } else {
      onError("The cited note might have been deleted.");
    }
  };

  const handleSendChat = async (e) => {
    if (e) e.preventDefault();
    if (!chatInput.trim() || chatLoading) return;

    const userQuery = chatInput;
    setChatInput("");
    onError(null);

    setChatHistory((prev) => [...prev, { role: "user", content: userQuery }]);
    setChatLoading(true);

    try {
      const res = await fetch(getApiUrl("/query"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: userQuery })
      });

      if (res.status === 503) {
        onError("Local LLM weights not found. Please run: 'python scripts/download_models.py' to download models.");
        throw new Error("Inference engine not loaded");
      }

      if (!res.ok) throw new Error("RAG query pipeline error");

      const data = await res.json();
      setChatHistory((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          sourceNoteIds: data.source_note_ids || []
        }
      ]);
    } catch (err) {
      console.error(err);
      setChatHistory((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Sorry, I encountered an error executing retrieval inference. Make sure models are downloaded.",
          sourceNoteIds: []
        }
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  return (
    <div className="chat-container">
      <div className="chat-history" role="log" aria-live="polite" aria-label="Chat conversation">
        {chatHistory.map((msg, idx) => (
          <div key={idx} style={{ display: "flex", flexDirection: "column", width: "100%" }}>
            <div className={`chat-msg ${msg.role}`}>
              <div>{msg.content}</div>
              {msg.role === "assistant" && msg.sourceNoteIds && msg.sourceNoteIds.length > 0 && (
                <div className="citations-panel">
                  <strong style={{ fontSize: "0.75rem", color: "var(--text-muted)", display: "block", marginBottom: "0.2rem" }}>
                    Source References:
                  </strong>
                  {msg.sourceNoteIds.map((noteId) => (
                    <button
                      key={noteId}
                      type="button"
                      className="citation-card"
                      onClick={() => handleCitationClick(noteId)}
                    >
                      📖 {getNoteTitle(noteId)}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {chatLoading && (
          <div className="chat-msg assistant" style={{ fontStyle: "italic" }}>
            🔄 Searching your notes and generating response...
          </div>
        )}

        <div ref={chatEndRef} />
      </div>

      <form className="chat-input-area" onSubmit={handleSendChat}>
        <input
          type="text"
          className="chat-input"
          aria-label="Ask a question about your saved notes"
          value={chatInput}
          onChange={(e) => setChatInput(e.target.value)}
          placeholder="Ask a question about your saved notes..."
          disabled={chatLoading}
        />
        <button type="submit" className="btn btn-primary" disabled={chatLoading}>
          Send
        </button>
      </form>
    </div>
  );
}
