import React, { useState, useEffect, useRef } from "react";

const cytoscape = typeof window !== "undefined" ? window.cytoscape : null;

export default function GraphPane({
  port,
  getApiUrl,
  notes,
  activeNote,
  refreshTrigger,
  onTriggerRefresh,
  onSelectNote,
  onError
}) {
  const [graphTag, setGraphTag] = useState("");
  const [graphSince, setGraphSince] = useState("all");
  const [linkSource, setLinkSource] = useState("");
  const [linkTarget, setLinkTarget] = useState("");
  const canvasRef = useRef(null);
  const cyRef = useRef(null);

  useEffect(() => {
    if (!port || !cytoscape) return;
    let active = true;

    async function loadGraph() {
      let sinceParam = "";
      if (graphSince !== "all") {
        const nowSec = Math.floor(Date.now() / 1000);
        let secondsAgo = 86400;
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

        const cyNodes = data.nodes.map((n) => ({
          group: "nodes",
          data: { id: n.id, label: n.title, tags: n.tags }
        }));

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
                    if (t.includes("work")) return "#8b5cf6";
                    if (t.includes("personal")) return "#10b981";
                    if (t.includes("security")) return "#ef4444";
                    return "#475569";
                  },
                  color: "#fff",
                  "text-valign": "center",
                  "text-halign": "center",
                  "font-size": "9px",
                  "font-family": "Outfit, system-ui, sans-serif",
                  width: "55px",
                  height: "55px",
                  "border-width": (node) => (activeNote?.id === node.id() ? "3px" : "0px"),
                  "border-color": "#06b6d4"
                }
              },
              {
                selector: "edge",
                style: {
                  width: 2,
                  "line-color": (edge) => {
                    const r = edge.data("reason");
                    if (r === "manual") return "#d946ef";
                    if (r === "tag_overlap") return "#06b6d4";
                    return "#f59e0b";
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

          cy.on("tap", "node", (evt) => {
            const clickedId = evt.target.id();
            const matched = notes.find((n) => n.id === clickedId);
            if (matched) onSelectNote(matched);
          });

          cyRef.current = cy;
        }
      } catch (err) {
        console.error("Failed to load knowledge graph canvas:", err);
        onError("Could not render knowledge graph from core service.");
      }
    }

    loadGraph();

    return () => {
      active = false;
      if (cyRef.current) {
        cyRef.current.destroy();
      }
    };
  }, [graphTag, graphSince, refreshTrigger, port, notes, activeNote?.id]);

  const handleEstablishLink = async (e) => {
    e.preventDefault();
    if (!linkSource || !linkTarget) return;

    try {
      onError(null);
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
      onTriggerRefresh();
    } catch (err) {
      onError(err.message);
      console.error(err);
    }
  };

  return (
    <div className="graph-container">
      <div className="graph-controls">
        <div className="graph-control-group">
          <strong>Filter Tag:</strong>
          <input
            type="text"
            aria-label="Filter graph by tag"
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
            aria-label="Filter graph by timeframe"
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

        <form onSubmit={handleEstablishLink} className="graph-control-group" style={{ marginLeft: "auto" }}>
          <strong>Manual Link:</strong>
          <select
            aria-label="Source note for manual link"
            className="graph-select"
            value={linkSource}
            onChange={(e) => setLinkSource(e.target.value)}
          >
            <option value="">Source note...</option>
            {notes.map((n) => (
              <option key={n.id} value={n.id}>{n.title || "Untitled"}</option>
            ))}
          </select>

          <span aria-hidden="true">🔗</span>

          <select
            aria-label="Target note for manual link"
            className="graph-select"
            value={linkTarget}
            onChange={(e) => setLinkTarget(e.target.value)}
          >
            <option value="">Target note...</option>
            {notes.map((n) => (
              <option key={n.id} value={n.id}>{n.title || "Untitled"}</option>
            ))}
          </select>

          <button type="submit" className="btn" style={{ padding: "0.3rem 0.8rem", fontSize: "0.85rem" }}>
            Link
          </button>
        </form>
      </div>

      <div className="graph-canvas" ref={canvasRef} role="img" aria-label="Knowledge graph visualization" />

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
  );
}
