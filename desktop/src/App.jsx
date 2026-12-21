import React, { useState, useEffect, useRef } from "react";
const cytoscape = typeof window !== "undefined" ? window.cytoscape : null;

// Check if we are running inside Tauri's webview
const isTauri = typeof window !== "undefined" && window.__TAURI_INTERNALS__ !== undefined;

export default function App() {
  const [port, setPort] = useState(null);
  const [notes, setNotes] = useState([]);
  const [activeNote, setActiveNote] = useState(null);
  const [recording, setRecording] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [statusMessage, setStatusMessage] = useState("Connected");
  const [error, setError] = useState(null);
  const [backendReady, setBackendReady] = useState(false);
  const [startupMessage, setStartupMessage] = useState("Starting NoteWeave backend...");

  // Theme: "dark" (default) or "light" â€” persisted in localStorage
  const [theme, setTheme] = useState(() => localStorage.getItem("noteweave-theme") || "dark");

  // Phase 2: RAG Chat Integration State
  const [activeTab, setActiveTab] = useState("editor"); // "editor" | "chat" | "graph"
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

  // Phase 3: Knowledge Graph View State
  const [graphTag, setGraphTag] = useState("");
  const [graphSince, setGraphSince] = useState("all"); // "all", "day", "week", "month"
  const [linkSource, setLinkSource] = useState("");
  const [linkTarget, setLinkTarget] = useState("");
  const [graphRefreshTrigger, setGraphRefreshTrigger] = useState(0);
  const canvasRef = useRef(null);
  const cyRef = useRef(null);

  // Apply data-theme to <html> whenever theme changes
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("noteweave-theme", theme);
  }, [theme]);

  // Load the backend port dynamically on mount
  useEffect(() => {
    async function resolveBackend() {
      if (isTauri) {
        try {
          setStartupMessage("Starting NoteWeave backend (first launch may take a moment)...");
          const { invoke } = await import("@tauri-apps/api/core");
          // get_backend_port retries for up to 10 seconds while the sidecar boots
          const backendPort = await invoke("get_backend_port");
          setPort(backendPort);
          setBackendReady(true);
          setError(null);
        } catch (err) {
          console.error("Tauri failed to resolve backend port:", err);
          setError("Backend failed to start. Try relaunching the application.");
          setBackendReady(true); // show the main UI even on error so user sees the message
        }
      } else {
        // Fallback for local browser dev testing
        setPort("8000");
        setBackendReady(true);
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

  // Initialize and update Cytoscape Knowledge Graph
  useEffect(() => {
    if (activeTab !== "graph" || !port) return;

    let active = true;

    async function loadGraph() {
      // Calculate since timestamp
      let sinceParam = "";
      if (graphSince !== "all") {
        const nowSec = Math.floor(Date.now() / 1000);
        let secondsAgo = 86400; // default 24h
        if (graphSince === "week") secondsAgo = 604800;
        if (graphSince === "month") secondsAgo = 2592000;
        sinceParam = `&since=${nowSec - secondsAgo}`;
      }

      const tagParam = graphTag ? `&tag=${encodeURIComponent(graphTag)}` : "";

      try {
        const res = await fetch(getApiUrl(`/graph?${tagParam}${sinceParam}`));
        if (!res.ok) throw new Error("Failed to load graph data");
        const data = await res.json();

        if (!active) return;

        // Map nodes to Cytoscape elements
        const cyNodes = data.nodes.map(n => ({
          group: "nodes",
          data: { id: n.id, label: n.title, tags: n.tags }
        }));

        // Map edges to Cytoscape elements
        const cyEdges = data.edges.map((e, idx) => ({
          group: "edges",
          data: {
            id: `e-${idx}`,
            source: e.source,
            target: e.target,
            reason: e.reason,
            weight: e.weight,
            label: e.reason === "embedding_similarity" ? `sim: ${e.weight}` : e.reason
          }
        }));

        // Render Cytoscape Canvas
        if (canvasRef.current) {
          const cy = cytoscape({
            container: canvasRef.current,
            elements: [...cyNodes, ...cyEdges],
            style: [
              {
                selector: "node",
                style: {
                  label: "data(label)",
                  "background-color": (node) => {
                    const t = node.data("tags") || [];
                    if (t.includes("work")) return "#8b5cf6"; // Purple
                    if (t.includes("personal")) return "#10b981"; // Emerald
                    if (t.includes("security")) return "#ef4444"; // Red
                    return "#475569"; // Slate default
                  },
                  color: "#fff",
                  "text-valign": "center",
                  "text-halign": "center",
                  "font-size": "9px",
                  "font-family": "Outfit, system-ui, sans-serif",
                  width: "55px",
                  height: "55px",
                  "border-width": (node) => (activeNote?.id === node.id() ? "3px" : "0px"),
                  "border-color": "#06b6d4" // Active node glow highlight
                }
              },
              {
                selector: "edge",
                style: {
                  width: 2,
                  "line-color": (edge) => {
                    const r = edge.data("reason");
                    if (r === "manual") return "#d946ef"; // Fuchsia
                    if (r === "tag_overlap") return "#06b6d4"; // Cyan
                    return "#f59e0b"; // Amber similarity
                  },
                  "target-arrow-shape": "none",
                  "curve-style": "bezier",
                  label: "data(label)",
                  "font-size": "7px",
                  color: "#94a3b8",
                  "text-rotation": "autorotate",
                  "text-margin-y": -8
                }
              }
            ],
            layout: {
              name: "cose",
              animate: true,
              refresh: 20,
              idealEdgeLength: 100,
              nodeOverlap: 20,
              nodeRepulsion: 400000
            }
          });

          // Click handler to open note in editor
          cy.on("tap", "node", (evt) => {
            const node = evt.target;
            const clickedId = node.id();
            const matched = notes.find(n => n.id === clickedId);
            if (matched) {
              setActiveNote(matched);
              setActiveTab("editor");
            }
          });

          cyRef.current = cy;
        }
      } catch (err) {
        console.error("Failed to load knowledge graph canvas:", err);
        setError("Could not render knowledge graph from core service.");
      }
    }

    loadGraph();

    return () => {
      active = false;
      if (cyRef.current) {
        cyRef.current.destroy();
      }
    };
  }, [activeTab, graphTag, graphSince, graphRefreshTrigger, port, notes]);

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

  const handleSendChat = async (e) => {
    if (e) e.preventDefault();
    if (!chatInput.trim() || chatLoading) return;

    const userQuery = chatInput;
    setChatInput("");
    setError(null);

    setChatHistory(prev => [...prev, { role: "user", content: userQuery }]);
    setChatLoading(true);

    try {
      const res = await fetch(getApiUrl("/query"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: userQuery })
      });

      if (res.status === 503) {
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

  // Phase 3: Create explicit note relationship links
  const handleEstablishLink = async (e) => {
    e.preventDefault();
    if (!linkSource || !linkTarget) return;

    try {
      setError(null);
      const res = await fetch(getApiUrl("/links"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source_id: linkSource,
          target_id: linkTarget,
          reason: "manual"
        })
      });

      if (!res.ok) {
        const errObj = await res.json();
        throw new Error(errObj.detail?.error?.message || "Failed to link notes");
      }

      setLinkSource("");
      setLinkTarget("");
      setGraphRefreshTrigger(prev => prev + 1);
    } catch (err) {
      setError(err.message);
      console.error(err);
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
    <>
      {/* Startup splash — shown while the bundled backend sidecar is booting */}
      {!backendReady && (
        <div style={{
          position: "fixed", inset: 0, display: "flex", flexDirection: "column",
          alignItems: "center", justifyContent: "center", background: "var(--bg)", zIndex: 9999
        }}>
          <h1 style={{ fontSize: "2rem", marginBottom: "1.5rem" }}>✨ NoteWeave</h1>
          <div style={{ color: "var(--text-secondary)", fontSize: "1rem", marginBottom: "2rem" }}>
            {startupMessage}
          </div>
          <div style={{
            width: "36px", height: "36px", border: "3px solid var(--border)",
            borderTop: "3px solid var(--accent)", borderRadius: "50%",
            animation: "spin 0.8s linear infinite"
          }} />
          <style>{"@keyframes spin { to { transform: rotate(360deg); } }"}</style>
        </div>
      )}
      {backendReady && (    <div style={{ display: "flex", flexDirection: "column", height: "92vh" }}>
      {/* Top Bar / Header */}
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.5rem" }}>
        <div>
          <h1 style={{ margin: 0 }}>âœ¨ NoteWeave</h1>
          <span role="status" aria-live="polite" style={{ fontSize: "0.85rem", color: statusMessage.includes("Offline") ? "var(--accent-red)" : "#10b981" }}>
            â— {statusMessage}
          </span>
        </div>
        
        <div style={{ display: "flex", gap: "1rem", alignItems: "center" }}>
          {recording ? (
            <button className="btn btn-recording" onClick={handleStopRecording}>
              ðŸ”´ Stop &amp; Save Note
            </button>
          ) : (
            <button className="btn btn-primary" onClick={handleStartRecording}>
              ðŸŽ™ï¸ Record Spoken Note
            </button>
          )}
          <button className="btn" onClick={handleCreateManualNote}>
            âž• New Note
          </button>
          {/* Theme toggle: sun = light, moon = dark */}
          <button
            id="theme-toggle"
            className="btn-theme"
            onClick={() => setTheme(t => t === "dark" ? "light" : "dark")}
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          >
            {theme === "dark" ? "â˜€ï¸" : "ðŸŒ™"}
          </button>
        </div>
      </header>

      {/* Error Alert Box */}
      {error && (
        <div role="alert" aria-live="assertive" style={{ background: "rgba(239, 68, 68, 0.15)", border: "1px solid var(--accent-red)", borderRadius: "8px", padding: "1rem", marginBottom: "1.5rem", color: "var(--accent-red-hover)" }}>
          <strong>âš ï¸ Warning:</strong> {error}
        </div>
      )}

      {/* Main App Grid */}
      <div className="app-container">
        {/* Sidebar Notes List */}
        <aside className="glass-panel sidebar" aria-label="Notes list">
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
                    if (activeTab === "graph") {
                      // Trigger border refresh inside cytoscape
                      setGraphRefreshTrigger(prev => prev + 1);
                    }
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

        {/* Dynamic Panel: Note Editor OR Chat Panel OR Knowledge Graph */}
        <main className="glass-panel main-content" aria-label="Workspace">
          {/* Tab Switcher Headers */}
          <div className="tabs-header" role="tablist" aria-label="Workspace views">
            <button 
              className={`tab-btn ${activeTab === "editor" ? "active" : ""}`}
              role="tab"
              aria-selected={activeTab === "editor"}
              onClick={() => setActiveTab("editor")}
            >
              ðŸ“ Note Editor
            </button>
            <button 
              className={`tab-btn ${activeTab === "chat" ? "active" : ""}`}
              role="tab"
              aria-selected={activeTab === "chat"}
              onClick={() => setActiveTab("chat")}
            >
              ðŸ’¬ Ask NoteWeave
            </button>
            <button 
              className={`tab-btn ${activeTab === "graph" ? "active" : ""}`}
              role="tab"
              aria-selected={activeTab === "graph"}
              onClick={() => setActiveTab("graph")}
            >
              ðŸ•¸ï¸ Knowledge Graph
            </button>
          </div>

          {activeTab === "editor" ? (
            activeNote ? (
              <>
                <div className="editor-header">
                  <input 
                    type="text" 
                    className="note-title-input"
                    aria-label="Note title" 
                    value={activeNote.title} 
                    onChange={(e) => handleUpdateNote({ title: e.target.value })}
                    placeholder="Untitled Note"
                  />
                  <button 
                    className="btn" 
                    style={{ background: "rgba(239, 68, 68, 0.15)", color: "#f87171" }}
                    onClick={() => handleDeleteNote(activeNote.id)}
                  >
                    ðŸ—‘ï¸ Delete
                  </button>
                </div>

                <textarea 
                  className="note-textarea"
                  aria-label="Note content"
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
                      <strong>ðŸŽ™ï¸ Audio Path:</strong> <code>{activeNote.audio_path}</code>
                    </div>
                  )}
                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", width: "100%", marginTop: "0.5rem" }}>
                    <strong>Tags:</strong>
                    {activeNote.tags?.map((tag, idx) => (
                      <span key={idx} className="tag-badge">{tag}</span>
                    ))}
                    <input 
                      type="text"
                      style={{ background: "var(--bg-panel-hover)", border: "none", outline: "none", color: "var(--text-primary)", padding: "0.2rem 0.5rem", borderRadius: "4px", fontSize: "0.8rem", width: "100px" }}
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
          ) : activeTab === "chat" ? (
            /* Phase 2: RAG AI Chat Panel */
            <div className="chat-container">
              <div className="chat-history">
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
                            <span 
                              key={noteId} 
                              className="citation-card"
                              onClick={() => handleCitationClick(noteId)}
                            >
                              ðŸ“– {getNoteTitle(noteId)}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                
                {chatLoading && (
                  <div className="chat-msg assistant" style={{ fontStyle: "italic" }}>
                    ðŸ”„ Llama is searching your notes and generating response...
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
          ) : (
            /* Phase 3: Knowledge Graph Visual Panel */
            <div className="graph-container">
              {/* Filter controls bar */}
              <div className="graph-controls">
                <div className="graph-control-group">
                  <strong>Filter Tag:</strong>
                  <input 
                    type="text"
                    className="graph-input-text"
                    value={graphTag}
                    onChange={(e) => setGraphTag(e.target.value)}
                    placeholder="e.g. work..."
                    style={{ width: "120px" }}
                  />
                </div>

                <div className="graph-control-group">
                  <strong>Timeframe:</strong>
                  <select 
                    className="graph-select" 
                    value={graphSince}
                    onChange={(e) => setGraphSince(e.target.value)}
                  >
                    <option value="all">All Time</option>
                    <option value="day">Last 24 Hours</option>
                    <option value="week">Last Week</option>
                    <option value="month">Last Month</option>
                  </select>
                </div>

                {/* Establish manual link group */}
                <form onSubmit={handleEstablishLink} className="graph-control-group" style={{ marginLeft: "auto" }}>
                  <strong>Manual Link:</strong>
                  <select 
                    className="graph-select"
                    value={linkSource}
                    onChange={(e) => setLinkSource(e.target.value)}
                  >
                    <option value="">Source note...</option>
                    {notes.map(n => <option key={n.id} value={n.id}>{n.title || "Untitled"}</option>)}
                  </select>
                  
                  <span>ðŸ”—</span>
                  
                  <select 
                    className="graph-select"
                    value={linkTarget}
                    onChange={(e) => setLinkTarget(e.target.value)}
                  >
                    <option value="">Target note...</option>
                    {notes.map(n => <option key={n.id} value={n.id}>{n.title || "Untitled"}</option>)}
                  </select>

                  <button type="submit" className="btn" style={{ padding: "0.3rem 0.8rem", fontSize: "0.85rem" }}>
                    Link
                  </button>
                </form>
              </div>

              {/* Cytoscape canvas container ref */}
              <div className="graph-canvas" ref={canvasRef} role="img" aria-label="Knowledge graph visualization" />

              {/* Graph Legend and guidance */}
              <div className="graph-legend">
                <span style={{ fontWeight: 600 }}>Relationships:</span>
                <div className="legend-item">
                  <span className="legend-color" style={{ background: "#d946ef" }} />
                  <span>Manual Link</span>
                </div>
                <div className="legend-item">
                  <span className="legend-color" style={{ background: "#06b6d4" }} />
                  <span>Tag Overlap</span>
                </div>
                <div className="legend-item">
                  <span className="legend-color" style={{ background: "#f59e0b" }} />
                  <span>Similarity (&ge; 0.70)</span>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
    )}
    </>
  );
}
