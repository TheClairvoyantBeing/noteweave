import React, { useState, useEffect } from "react";
import EditorPane from "./components/EditorPane";
import ChatPane from "./components/ChatPane";
import GraphPane from "./components/GraphPane";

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
  const [theme, setTheme] = useState(() => localStorage.getItem("noteweave-theme") || "dark");
  const [activeTab, setActiveTab] = useState("editor");
  const [graphRefreshTrigger, setGraphRefreshTrigger] = useState(0);

  const getApiUrl = (endpoint) => `http://127.0.0.1:${port}${endpoint}`;
  const formatDate = (timestamp) => new Date(timestamp * 1000).toLocaleString();
  const openNoteInEditor = (note) => {
    setActiveNote(note);
    setActiveTab("editor");
  };

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("noteweave-theme", theme);
  }, [theme]);

  useEffect(() => {
    async function resolveBackend() {
      if (!isTauri) {
        setPort("8000");
        setBackendReady(true);
        return;
      }
      try {
        setStartupMessage("Starting NoteWeave backend (first launch may take a moment)...");
        const { invoke } = await import("@tauri-apps/api/core");
        setPort(await invoke("get_backend_port"));
        setError(null);
      } catch (err) {
        console.error("Tauri failed to resolve backend port:", err);
        setError("Backend failed to start. Try relaunching the application.");
      } finally {
        setBackendReady(true);
      }
    }
    resolveBackend();
  }, []);

  useEffect(() => {
    if (port) fetchNotes();
  }, [port]);

  const fetchNotes = async () => {
    try {
      setStatusMessage("Fetching notes...");
      const res = await fetch(getApiUrl("/notes"));
      if (!res.ok) throw new Error("Failed to fetch notes");
      const data = await res.json();
      setNotes(data.notes || []);
      if (data.notes?.length > 0 && !activeNote) setActiveNote(data.notes[0]);
      setStatusMessage("Connected");
    } catch (err) {
      console.error(err);
      setStatusMessage("Offline - Core Service Unreachable");
    }
  };

  const apiPost = async (path, body) => {
    const opts = { method: "POST" };
    if (body) {
      opts.headers = { "Content-Type": "application/json" };
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(getApiUrl(path), opts);
    if (!res.ok) throw new Error(`Request failed: ${path}`);
    return res.json();
  };

  const handleStartRecording = async () => {
    try {
      setError(null);
      const data = await apiPost("/record/start");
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
      const newNote = await apiPost("/notes/from-recording", { session_id: sessionId });
      setNotes((prev) => [newNote, ...prev]);
      setSessionId(null);
      setStatusMessage("Note created successfully");
      openNoteInEditor(newNote);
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
      const newNote = await apiPost("/notes", { content: "New note text...", title: "Untitled Note", tags: [] });
      setNotes((prev) => [newNote, ...prev]);
      openNoteInEditor(newNote);
    } catch (err) {
      setError("Failed to create manual note.");
      console.error(err);
    }
  };

  const handleUpdateNote = async (updatedFields) => {
    if (!activeNote) return;
    const updatedNote = { ...activeNote, ...updatedFields };
    setActiveNote(updatedNote);
    setNotes((prev) => prev.map((n) => (n.id === activeNote.id ? updatedNote : n)));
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
      setNotes((prev) => {
        const remaining = prev.filter((n) => n.id !== id);
        if (activeNote?.id === id) setActiveNote(remaining[0] || null);
        return remaining;
      });
      setStatusMessage("Note deleted");
    } catch (err) {
      console.error(err);
      setError("Failed to delete note.");
    }
  };

  if (!backendReady) {
    return (
      <div style={{ position: "fixed", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", background: "var(--bg)", zIndex: 9999 }}>
        <h1 style={{ fontSize: "2rem", marginBottom: "1.5rem" }}>✨ NoteWeave</h1>
        <div style={{ color: "var(--text-secondary)", fontSize: "1rem", marginBottom: "2rem" }}>{startupMessage}</div>
        <div style={{ width: "36px", height: "36px", border: "3px solid var(--border)", borderTop: "3px solid var(--accent)", borderRadius: "50%", animation: "spin 0.8s linear infinite" }} />
        <style>{"@keyframes spin { to { transform: rotate(360deg); } }"}</style>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "92vh" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.5rem" }}>
        <div>
          <h1 style={{ margin: 0 }}>✨ NoteWeave</h1>
          <span role="status" aria-live="polite" style={{ fontSize: "0.85rem", color: statusMessage.includes("Offline") ? "var(--accent-red)" : "#10b981" }}>● {statusMessage}</span>
        </div>
        <div style={{ display: "flex", gap: "1rem", alignItems: "center" }}>
          {recording ? (
            <button className="btn btn-recording" onClick={handleStopRecording}>🔴 Stop &amp; Save Note</button>
          ) : (
            <button className="btn btn-primary" onClick={handleStartRecording}>🎙️ Record Spoken Note</button>
          )}
          <button className="btn" onClick={handleCreateManualNote}>➕ New Note</button>
          <button id="theme-toggle" className="btn-theme" onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))} title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"} aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}>
            {theme === "dark" ? "☀️" : "🌙"}
          </button>
        </div>
      </header>

      {error && (
        <div role="alert" aria-live="assertive" style={{ background: "rgba(239, 68, 68, 0.15)", border: "1px solid var(--accent-red)", borderRadius: "8px", padding: "1rem", marginBottom: "1.5rem", color: "var(--accent-red-hover)" }}>
          <strong>⚠️ Warning:</strong> {error}
        </div>
      )}

      <div className="app-container">
        <aside className="glass-panel sidebar" aria-label="Notes list">
          <h2>Your Notes</h2>
          <div className="notes-list">
            {notes.length === 0 ? (
              <div style={{ color: "var(--text-muted)", fontSize: "0.9rem", padding: "1rem", textAlign: "center" }}>No notes found. Tap record or New Note to begin.</div>
            ) : (
              notes.map((note) => (
                <div key={note.id} className={`note-item ${activeNote?.id === note.id ? "active" : ""}`} onClick={() => { setActiveNote(note); if (activeTab === "graph") setGraphRefreshTrigger((prev) => prev + 1); }}>
                  <div className="note-item-title">{note.title || "Untitled Note"}</div>
                  <div className="note-item-excerpt">{note.content}</div>
                  <div className="note-item-meta">{formatDate(note.created_at)}</div>
                </div>
              ))
            )}
          </div>
        </aside>

        <main className="glass-panel main-content" aria-label="Workspace">
          <div className="tabs-header" role="tablist" aria-label="Workspace views">
            <button className={`tab-btn ${activeTab === "editor" ? "active" : ""}`} role="tab" aria-selected={activeTab === "editor"} onClick={() => setActiveTab("editor")}>📝 Note Editor</button>
            <button className={`tab-btn ${activeTab === "chat" ? "active" : ""}`} role="tab" aria-selected={activeTab === "chat"} onClick={() => setActiveTab("chat")}>💬 Ask NoteWeave</button>
            <button className={`tab-btn ${activeTab === "graph" ? "active" : ""}`} role="tab" aria-selected={activeTab === "graph"} onClick={() => setActiveTab("graph")}>🕸️ Knowledge Graph</button>
          </div>
          {activeTab === "editor" ? (
            <EditorPane activeNote={activeNote} onUpdateNote={handleUpdateNote} onDeleteNote={handleDeleteNote} formatDate={formatDate} />
          ) : activeTab === "chat" ? (
            <ChatPane getApiUrl={getApiUrl} notes={notes} onSelectNote={openNoteInEditor} onError={setError} />
          ) : (
            <GraphPane port={port} getApiUrl={getApiUrl} notes={notes} activeNote={activeNote} refreshTrigger={graphRefreshTrigger} onTriggerRefresh={() => setGraphRefreshTrigger((prev) => prev + 1)} onSelectNote={openNoteInEditor} onError={setError} />
          )}
        </main>
      </div>
    </div>
  );
}
