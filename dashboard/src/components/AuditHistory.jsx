import { useCallback, useEffect, useState } from "react";

export default function AuditHistory() {
    const [rounds, setRounds] = useState([]);
    const [available, setAvailable] = useState(true);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(true);
    const [runFilter, setRunFilter] = useState("");

    const fetchHistory = useCallback(async () => {
        setLoading(true);
        try {
            const query = runFilter.trim() ? `?runId=${encodeURIComponent(runFilter.trim())}` : "";
            const res = await fetch(`http://${window.location.hostname}:8000/audit/rounds${query}`);
            if (!res.ok) {
                throw new Error(`HTTP ${res.status}`);
            }
            const data = await res.json();
            setAvailable(Boolean(data.available));
            setRounds(Array.isArray(data.rounds) ? data.rounds : []);
            setError(data.error || null);
        } catch (err) {
            setAvailable(false);
            setRounds([]);
            setError(err.message || "Unable to reach FastAPI audit proxy");
        } finally {
            setLoading(false);
        }
    }, [runFilter]);

    useEffect(() => {
        fetchHistory();
        const timer = setInterval(fetchHistory, 10000);
        return () => clearInterval(timer);
    }, [fetchHistory]);

    return (
        <div className="glass-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 12 }}>
                <div>
                    <div style={{ fontWeight: 600, fontSize: 15 }}>Training Round Audit History</div>
                    <div style={{ fontSize: 12, color: "#8b949e", marginTop: 2 }}>
                        SQLite-persisted federated round metadata · No patient data or model weights
                    </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <span style={{
                        fontSize: 11,
                        fontWeight: 600,
                        padding: "4px 10px",
                        borderRadius: 6,
                        background: available ? "rgba(35,134,54,0.15)" : "rgba(248,81,73,0.15)",
                        color: available ? "#3fb950" : "#f85149",
                        border: `1px solid ${available ? "rgba(35,134,54,0.3)" : "rgba(248,81,73,0.3)"}`,
                    }}>
                        {available ? "● Audit Service Online" : "○ Audit Service Offline"}
                    </span>
                    <input
                        type="text"
                        value={runFilter}
                        onChange={(e) => setRunFilter(e.target.value)}
                        placeholder="Filter by Run ID..."
                        style={{
                            background: "#0a0e14",
                            border: "1px solid rgba(255,255,255,0.12)",
                            borderRadius: 6,
                            padding: "6px 10px",
                            color: "#e6edf3",
                            fontSize: 12,
                            width: 180,
                        }}
                    />
                    <button
                        onClick={fetchHistory}
                        style={{
                            background: "rgba(88,166,255,0.12)",
                            border: "1px solid rgba(88,166,255,0.3)",
                            borderRadius: 6,
                            padding: "6px 12px",
                            color: "#58a6ff",
                            fontSize: 12,
                            fontWeight: 600,
                            cursor: "pointer",
                        }}
                    >
                        {loading ? "Refreshing..." : "Refresh"}
                    </button>
                </div>
            </div>

            {!available && (
                <div style={{
                    background: "rgba(210,153,34,0.08)",
                    border: "1px solid rgba(210,153,34,0.35)",
                    borderRadius: 8,
                    padding: "10px 14px",
                    marginBottom: 16,
                    fontSize: 12,
                    color: "#d29922",
                }}>
                    Audit service is currently unavailable ({error || "offline"}). Federated training continues unaffected.
                </div>
            )}

            {rounds.length === 0 ? (
                <div style={{ padding: "32px 16px", textAlign: "center", color: "#8b949e", fontSize: 13 }}>
                    {loading ? "Loading round audit history..." : "No audited training rounds recorded yet."}
                </div>
            ) : (
                <div style={{ overflowX: "auto" }}>
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                        <thead>
                            <tr style={{ borderBottom: "1px solid rgba(255,255,255,0.1)", color: "#8b949e", textAlign: "left" }}>
                                <th style={{ padding: "10px 8px" }}>Run ID</th>
                                <th style={{ padding: "10px 8px" }}>Round</th>
                                <th style={{ padding: "10px 8px" }}>Clients</th>
                                <th style={{ padding: "10px 8px" }}>Participants</th>
                                <th style={{ padding: "10px 8px" }}>Metrics</th>
                                <th style={{ padding: "10px 8px" }}>Recorded (UTC)</th>
                            </tr>
                        </thead>
                        <tbody>
                            {rounds.map((row) => {
                                const acc = row.metrics?.global_accuracy;
                                const loss = row.metrics?.global_loss;
                                const quar = row.metrics?.nodes_quarantined;
                                return (
                                    <tr key={`${row.runId}-${row.roundNumber}`} style={{ borderBottom: "1px solid rgba(255,255,255,0.05)" }}>
                                        <td style={{ padding: "10px 8px", color: "#bc8cff", fontFamily: "monospace" }}>{row.runId}</td>
                                        <td style={{ padding: "10px 8px", color: "#58a6ff", fontWeight: 700 }}>#{row.roundNumber}</td>
                                        <td style={{ padding: "10px 8px", color: "#e6edf3" }}>{row.clientCount}</td>
                                        <td style={{ padding: "10px 8px", color: "#8b949e" }}>
                                            {(row.participatingClientIds || []).join(", ") || "—"}
                                        </td>
                                        <td style={{ padding: "10px 8px", color: "#e6edf3" }}>
                                            {acc !== undefined ? `Acc: ${(acc <= 1 ? acc * 100 : acc).toFixed(1)}%` : ""}
                                            {loss !== undefined ? ` · Loss: ${Number(loss).toFixed(4)}` : ""}
                                            {quar !== undefined ? ` · Quarantined: ${quar}` : ""}
                                        </td>
                                        <td style={{ padding: "10px 8px", color: "#8b949e", whiteSpace: "nowrap" }}>
                                            {row.recordedAtUtc ? new Date(row.recordedAtUtc).toISOString().replace("T", " ").slice(0, 19) + "Z" : "—"}
                                        </td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            )}
        </div>
    );
}
