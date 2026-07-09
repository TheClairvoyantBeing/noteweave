import React, { useState, useEffect, useRef } from "react";

// Check if we are running inside Tauri's webview
const isTauri = typeof window !== "undefined" && window.__TAURI_INTERNALS__ !== undefined;

export default function App() {
  const [port, setPort] = useState(null);
  const [notes, setNotes] = useState([]);
  const [activeNote, setActiveNote] = useState(null);
  const [recording, setRecording] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [statusMessage, setStatusMessage] = useState("Connecting to backend...");
  const [error, setError] = useState(null);

  // Phase 2: RAG Chat Integration State
  const [activeTab, setActiveTab] = useState("editor"); // "editor" or "chat"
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

  // Load the backend port dynamically on mount
  useEffect(() => {
    async function resolveBackend() {
      if (isTauri) {
        try {
          const { invoke } = await import("@tauri-apps/api/core");
          const backendPort = await invoke("get_backend_port");
          setPort(backendPort);
          setError(null);
        } catch (err) {
          console.error("Tauri failed to resolve backend port:", err);
          setError("Could not read backend port from lockfile. Please verify the Python core service is running.");
        }
      } else {
        // Fallback for local browser testing
        setPort("8000");
      }
    }
    resolveBackend();
  }, []);

  // Fetch notes whenever port resolves
  useEffect(() => {
    if (port) {
      fetchNotes();
    }
  }, [port]);

  // Scroll chat history container on new message
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatHistory, chatLoading]);

  const getApiUrl = (endpoint) => `http://127.0.0.1:${port}${endpoint}`;

  const fetchNotes = async () => {
    try {
      setStatusMessage("Fetching notes...");
      const res = await fetch(getApiUrl("/notes"));
      if (!res.ok) throw new Error("Failed to fetch notes");
      const data = await res.json();
      setNotes(data.notes || []);
      if (data.notes && data.notes.length > 0 && !activeNote) {
        setActiveNote(data.notes[0]);
      }
      setStatusMessage("Connected");
    } catch (err) {
      console.error(err);
      setStatusMessage("Offline - Core Service Unreachable");
    }
  };

  const handleStartRecording = async () => {
    try {
      setError(null);
      const res = await fetch(getApiUrl("/record/start"), { method: "POST" });
      if (!res.ok) throw new Error("Could not start recording");
      const data = await res.json();
      setSessionId(data.session_id);
      setRecording(true);
      setStatusMessage("Recording voice input...");
    } catch (err) {
      setError("Failed to start voice capture. Make sure microphone permissions are granted.");
      console.error(err);
    }
  };

  const handleStopRecording = async () => {
    if (!sessionId) return;
    try {
      setRecording(false);
      setStatusMessage("Transcribing and saving note...");
      const res = await fetch(getApiUrl("/notes/from-recording"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId })
      });
      if (!res.ok) throw new Error("Failed to transcribe and save note");
      
      const newNote = await res.json();
      setNotes(prev => [newNote, ...prev]);
      setActiveNote(newNote);
      setSessionId(null);
      setStatusMessage("Note created successfully");
      
      // Auto switch back to Editor to view the transcribed result
      setActiveTab("editor");
    } catch (err) {
      setError("Failed to complete transcription pipeline.");
      console.error(err);
      setRecording(false);
      setSessionId(null);
      setStatusMessage("Connected");
    }
  };

  const handleCreateManualNote = async () => {
    try {
      const res = await fetch(getApiUrl("/notes"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content: "New note text...", title: "Untitled Note", tags: [] })
      });
      if (!res.ok) throw new Error("Failed to create note");
      const newNote = await res.json();
      setNotes(prev => [newNote, ...prev]);
      setActiveNote(newNote);
      setActiveTab("editor");
    } catch (err) {
      setError("Failed to create manual note.");
      console.error(err);
    }
  };

  const handleUpdateNote = async (updatedFields) => {
    if (!activeNote) return;
    
    // Optimistic UI update
    const updatedNote = { ...activeNote, ...updatedFields };
    setActiveNote(updatedNote);
    setNotes(prev => prev.map(n => n.id === activeNote.id ? updatedNote : n));

    try {
      const res = await fetch(getApiUrl(`/notes/${activeNote.id}`), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updatedFields)
      });
      if (!res.ok) throw new Error("Failed to update note");
    } catch (err) {
      console.error(err);
      setError("Failed to save changes back to SQLite database.");
    }
  };

  const handleDeleteNote = async (id) => {
    if (!id) return;
    try {
      const res = await fetch(getApiUrl(`/notes/${id}`), { method: "DELETE" });
      if (!res.ok) throw new Error("Failed to delete note");
      
      setNotes(prev => prev.filter(n => n.id !== id));
      if (activeNote && activeNote.id === id) {
        const remaining = notes.filter(n => n.id !== id);
        setActiveNote(remaining.length > 0 ? remaining[0] : null);
      }
      setStatusMessage("Note deleted");
    } catch (err) {
      console.error(err);
      setError("Failed to delete note.");
    }
  };

  // Phase 2: RAG Chat query endpoint call handler
  const handleSendChat = async (e) => {
    if (e) e.preventDefault();
    if (!chatInput.trim() || chatLoading) return;

    const userQuery = chatInput;
    setChatInput("");
    setError(null);

    // Append user message
    setChatHistory(prev => [...prev, { role: "user", content: userQuery }]);
    setChatLoading(true);

    try {
      const res = await fetch(getApiUrl("/query"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: userQuery })
      });

      if (res.status === 503) {
        const errData = await res.json();
        setError("Local LLM weights not found. Please run: 'python scripts/download_models.py' to download models.");
        throw new Error("Inference engine not loaded");
      }

      if (!res.ok) throw new Error("RAG query pipeline error");

      const data = await res.json();
      setChatHistory(prev => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          sourceNoteIds: data.source_note_ids || []
        }
      ]);
    } catch (err) {
      console.error(err);
      setChatHistory(prev => [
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

  const handleCitationClick = (noteId) => {
    const matched = notes.find(n => n.id === noteId);
    if (matched) {
      setActiveNote(matched);
      setActiveTab("editor");
    } else {
      setError("The cited note might have been deleted.");
    }
  };

  const getNoteTitle = (noteId) => {
    const matched = notes.find(n => n.id === noteId);
    return matched ? matched.title || "Untitled Note" : "Deleted Note";
  };

  const formatDate = (timestamp) => {
    return new Date(timestamp * 1000).toLocaleString();
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "92vh" }}>
      {/* Top Bar / Header */}
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.5rem" }}>
        <div>
          <h1 style={{ margin: 0 }}>✨ NoteWeave</h1>
          <span style={{ fontSize: "0.85rem", color: statusMessage.includes("Offline") ? "#ef4444" : "#10b981" }}>
            ● {statusMessage}
          </span>
        </div>
        
        <div style={{ display: "flex", gap: "1rem" }}>
          {recording ? (
            <button className="btn btn-recording" onClick={handleStopRecording}>
              🔴 Stop & Save Note
            </button>
          ) : (
            <button className="btn btn-primary" onClick={handleStartRecording}>
              🎙️ Record Spoken Note
            </button>
          )}
          <button className="btn" onClick={handleCreateManualNote}>
            ➕ New Note
          </button>
        </div>
      </header>

      {/* Error Alert Box */}
      {error && (
        <div style={{ background: "rgba(239, 68, 68, 0.15)", border: "1px solid rgba(239, 68, 68, 0.4)", borderRadius: "8px", padding: "1rem", marginBottom: "1.5rem", color: "#fca5a5" }}>
          <strong>⚠️ Warning:</strong> {error}
        </div>
      )}

      {/* Main App Grid */}
      <div className="app-container">
        {/* Sidebar Notes List */}
        <aside className="glass-panel sidebar">
          <h2>Your Notes</h2>
          <div className="notes-list">
            {notes.length === 0 ? (
              <div style={{ color: "var(--text-muted)", fontSize: "0.9rem", padding: "1rem", textAlign: "center" }}>
                No notes found. Tap record or New Note to begin.
              </div>
            ) : (
              notes.map((note) => (
                <div 
                  key={note.id} 
                  className={`note-item ${activeNote?.id === note.id ? "active" : ""}`}
                  onClick={() => {
                    setActiveNote(note);
                    setActiveTab("editor");
                  }}
                >
                  <div className="note-item-title">{note.title || "Untitled Note"}</div>
                  <div className="note-item-excerpt">{note.content}</div>
                  <div className="note-item-meta">{formatDate(note.created_at)}</div>
                </div>
              ))
            )}
          </div>
        </aside>

        {/* Dynamic Panel: Note Editor OR Chat Panel */}
        <main className="glass-panel main-content">
          {/* Tab Switcher Headers */}
          <div className="tabs-header">
            <button 
              className={`tab-btn ${activeTab === "editor" ? "active" : ""}`}
              onClick={() => setActiveTab("editor")}
            >
              📝 Note Editor
            </button>
            <button 
              className={`tab-btn ${activeTab === "chat" ? "active" : ""}`}
              onClick={() => setActiveTab("chat")}
            >
              💬 Ask NoteWeave (AI Chat)
            </button>
          </div>

          {activeTab === "editor" ? (
            activeNote ? (
              <>
                <div className="editor-header">
                  <input 
                    type="text" 
                    className="note-title-input" 
                    value={activeNote.title} 
                    onChange={(e) => handleUpdateNote({ title: e.target.value })}
                    placeholder="Untitled Note"
                  />
                  <button 
                    className="btn" 
                    style={{ background: "rgba(239, 68, 68, 0.15)", color: "#f87171" }}
                    onClick={() => handleDeleteNote(activeNote.id)}
                  >
                    🗑️ Delete
                  </button>
                </div>

                <textarea 
                  className="note-textarea"
                  value={activeNote.content}
                  onChange={(e) => handleUpdateNote({ content: e.target.value })}
                  placeholder="Start writing..."
                />

                <div className="note-meta-panel">
                  <div>
                    <strong>Created:</strong> {formatDate(activeNote.created_at)}
                  </div>
                  {activeNote.audio_path && (
                    <div>
                      <strong>🎙️ Audio Path:</strong> <code>{activeNote.audio_path}</code>
                    </div>
                  )}
                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", width: "100%", marginTop: "0.5rem" }}>
                    <strong>Tags:</strong>
                    {activeNote.tags?.map((tag, idx) => (
                      <span key={idx} className="tag-badge">{tag}</span>
                    ))}
                    <input 
                      type="text"
                      style={{ background: "rgba(255,255,255,0.05)", border: "none", outline: "none", color: "#fff", padding: "0.2rem 0.5rem", borderRadius: "4px", fontSize: "0.8rem", width: "100px" }}
                      placeholder="+ Add tag..."
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && e.target.value.trim()) {
                          const newTag = e.target.value.trim();
                          if (!activeNote.tags?.includes(newTag)) {
                            handleUpdateNote({ tags: [...(activeNote.tags || []), newTag] });
                          }
                          e.target.value = "";
                        }
                      }}
                    />
                  </div>
                </div>
              </>
            ) : (
              <div style={{ display: "flex", flex: 1, alignItems: "center", justifyContent: "center", color: "var(--text-muted)" }}>
                <h3>Select a note or create a new one to start writing.</h3>
              </div>
            )
          ) : (
            /* Phase 2: RAG AI Chat Panel */
            <div className="chat-container">
              <div className="chat-history">
                {chatHistory.map((msg, idx) => (
                  <div key={idx} style={{ display: "flex", flexDirection: "column", width: "100%" }}>
                    <div className={`chat-msg ${msg.role}`}>
                      <div>{msg.content}</div>
                      
                      {/* Interactive Grounding Citations */}
                      {msg.role === "assistant" && msg.sourceNoteIds && msg.sourceNoteIds.length > 0 && (
                        <div className="citations-panel">
                          <strong style={{ fontSize: "0.75rem", color: "var(--text-muted)", display: "block", marginBottom: "0.2rem" }}>
                            Source References:
                          </strong>
                          {msg.sourceNoteIds.map((noteId) => (
                            <span 
                              key={noteId} 
                              className="citation-card"
                              onClick={() => handleCitationClick(noteId)}
                            >
                              📖 {getNoteTitle(noteId)}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                
                {chatLoading && (
                  <div className="chat-msg assistant" style={{ fontStyle: "italic" }}>
                    🔄 Llama is searching your notes and generating response...
                  </div>
                )}
                
                <div ref={chatEndRef} />
              </div>

              {/* Chat Input Area */}
              <form className="chat-input-area" onSubmit={handleSendChat}>
                <input 
                  type="text" 
                  className="chat-input"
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
          )}
        </main>
      </div>
    </div>
  );
}
