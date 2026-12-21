import React from "react";

export default function EditorPane({
  activeNote,
  onUpdateNote,
  onDeleteNote,
  formatDate
}) {
  if (!activeNote) {
    return (
      <div style={{ display: "flex", flex: 1, alignItems: "center", justifyContent: "center", color: "var(--text-muted)" }}>
        <h3>Select a note or create a new one to start writing.</h3>
      </div>
    );
  }

  return (
    <>
      <div className="editor-header">
        <input
          type="text"
          className="note-title-input"
          aria-label="Note title"
          value={activeNote.title}
          onChange={(e) => onUpdateNote({ title: e.target.value })}
          placeholder="Untitled Note"
        />
        <button
          className="btn"
          style={{ background: "rgba(239, 68, 68, 0.15)", color: "#f87171" }}
          onClick={() => onDeleteNote(activeNote.id)}
        >
          🗑️ Delete
        </button>
      </div>

      <textarea
        className="note-textarea"
        aria-label="Note content"
        value={activeNote.content}
        onChange={(e) => onUpdateNote({ content: e.target.value })}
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
            aria-label="Add tag"
            style={{ background: "var(--bg-panel-hover)", border: "none", outline: "none", color: "var(--text-primary)", padding: "0.2rem 0.5rem", borderRadius: "4px", fontSize: "0.8rem", width: "100px" }}
            placeholder="+ Add tag..."
            onKeyDown={(e) => {
              if (e.key === "Enter" && e.target.value.trim()) {
                const newTag = e.target.value.trim();
                if (!activeNote.tags?.includes(newTag)) {
                  onUpdateNote({ tags: [...(activeNote.tags || []), newTag] });
                }
                e.target.value = "";
              }
            }}
          />
        </div>
      </div>
    </>
  );
}
