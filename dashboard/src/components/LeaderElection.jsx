import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, RadarChart, PolarGrid, PolarAngleAxis, Radar, Legend } from "recharts";

const SEVERITY_COLORS = { "Critical": "#f85149", "Severe": "#d29922", "Moderate": "#58a6ff" };

// Cosine similarity between two vectors
function cosineSim(a, b) {
    const dot = a.reduce((s, v, i) => s + v * (b[i] || 0), 0);
    const normA = Math.sqrt(a.reduce((s, v) => s + v * v, 0));
    const normB = Math.sqrt(b.reduce((s, v) => s + v * v, 0));
    return normA && normB ? (dot / (normA * normB)).toFixed(4) : "—";
}

export default function LeaderElection({ raftState, raftEvents, nodeStates, trainingStatus }) {
    const [votingStatus, setVotingStatus] = useState({ candidates: [], scores: {} });
    const [electionAnim, setElectionAnim] = useState(false);
    const [termLog, setTermLog] = useState([]);
    const [recoveryMsg, setRecoveryMsg] = useState(null);
    const [prevVector, setPrevVector] = useState(null);

    useEffect(() => {
        const latestEvent = raftEvents[0];
        if (!latestEvent) return;
        if (latestEvent.event_type === "election_start") {
            setElectionAnim(true);
            setVotingStatus({ candidates: latestEvent.candidates, scores: {} });
        }
        if (latestEvent.event_type === "vote_cast") {
            setVotingStatus(prev => ({ ...prev, scores: latestEvent.current_scores }));
        }
        if (latestEvent.event_type === "election_complete") {
            setElectionAnim(false);
            setVotingStatus({ candidates: [], scores: {} });
            setTermLog(prev => [{
                term: latestEvent.term, leader: latestEvent.new_leader,
                duration: latestEvent.election_duration_ms, ts: new Date().toLocaleTimeString(),
            }, ...prev].slice(0, 10));
        }
        if (latestEvent.event_type === "round_resume") {
            setRecoveryMsg(`Round ${latestEvent.round_id} resumed — ${latestEvent.gradients_recovered} gradients recovered.`);
            setTimeout(() => setRecoveryMsg(null), 8000);
        }
    }, [raftEvents]);

    // Track previous vector for cosine similarity
    useEffect(() => {
        if (trainingStatus?.batch_data?.node_vector) {
            setPrevVector(v => v === null ? trainingStatus.batch_data.node_vector : v);
        }
    }, [trainingStatus?.batch_data?.node_vector]);

    const simulateFailure = async () => {
        try { await fetch(`http://${window.location.hostname}:8000/simulate/fail_leader`, { method: "POST" }); }
        catch (e) { console.error(e); }
    };

    const bd = trainingStatus?.batch_data;
    const gf = trainingStatus?.gradient_features;
    const isCollecting = trainingStatus?.status === "DATA_COLLECTION" && bd;
    const isTraining = trainingStatus?.status === "LOCAL_TRAINING" && gf;
    const similarity = (isCollecting && bd?.node_vector && prevVector)
        ? cosineSim(bd.node_vector, prevVector) : null;

    return (
        <div className="glass-card">
            {/* Header */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
                <div>
                    <div style={{ fontWeight: 600, fontSize: 15 }}>Raft Leader Election</div>
                    <div style={{ fontSize: 12, color: "#8b949e" }}>Dynamic · Consensus Integrity</div>
                </div>
                <button onClick={simulateFailure} style={{ padding: "8px 16px", borderRadius: 8, border: "none", cursor: "pointer", background: "#f85149", color: "white", fontSize: 12, fontWeight: 600 }}>
                    ⚡ Simulate Node Failure
                </button>
            </div>

            {/* Leader / Election status box */}
            <div style={{
                background: "#0a0e14", borderRadius: 10, padding: 16, marginBottom: 16,
                border: `1px solid ${raftState.election_in_progress ? "#d29922" : "rgba(255,255,255,0.1)"}`,
                transition: "all 0.3s",
                boxShadow: raftState.election_in_progress ? "0 0 15px rgba(210,153,34,0.15)" : "none"
            }}>
                {!raftState.election_in_progress ? (
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                        <div>
                            <div style={{ fontSize: 11, color: "#8b949e", marginBottom: 4 }}>CURRENT LEADER</div>
                            <div style={{ fontSize: 16, fontWeight: 700, display: "flex", alignItems: "center", gap: 8 }}>
                                <span style={{ fontSize: 20 }}>👑</span>
                                {nodeStates[raftState.current_leader]?.name || raftState.current_leader}
                            </div>
                        </div>
                        <div style={{ textAlign: "right" }}>
                            <div style={{ fontSize: 11, color: "#8b949e" }}>ELECTION TERM</div>
                            <div style={{ fontSize: 22, fontWeight: 700, color: "#bc8cff" }}>{raftState.current_term}</div>
                        </div>
                    </div>
                ) : (
                    <div>
                        <div style={{ fontSize: 11, color: "#d29922", fontWeight: 600, marginBottom: 12, letterSpacing: 1 }}>ELECTION IN PROGRESS: TERM {raftState.current_term + 1}</div>
                        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                            {votingStatus.candidates.map(c => (
                                <div key={c} style={{ fontSize: 12 }}>
                                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                                        <span style={{ color: "#8b949e" }}>{nodeStates[c]?.name || c}</span>
                                        <span style={{ color: "#d29922", fontWeight: 700 }}>{votingStatus.scores[c] || 0} votes</span>
                                    </div>
                                    <div style={{ height: 4, background: "rgba(255,255,255,0.05)", borderRadius: 2 }}>
                                        <div style={{ height: "100%", background: "#d29922", borderRadius: 2, width: `${((votingStatus.scores[c] || 0) / 5) * 100}%`, transition: "width 0.3s ease" }} />
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                <div style={{ marginTop: 12 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "#8b949e", marginBottom: 4 }}>
                        <span>Round {raftState.current_round} · Gradient collection</span>
                        <span>{raftState.gradients_collected}/{raftState.total_nodes}</span>
                    </div>
                    <div style={{ height: 6, background: "rgba(255,255,255,0.1)", borderRadius: 3, overflow: "hidden" }}>
                        <div style={{ height: "100%", borderRadius: 3, background: "linear-gradient(90deg, #58a6ff, #bc8cff)", width: `${(raftState.gradients_collected / (raftState.total_nodes || 1)) * 100}%`, transition: "width 0.4s" }} />
                    </div>
                </div>
            </div>

            {/* ─── GRADIENT VECTOR PANEL (privacy-safe, no PII) ─── */}
            {isCollecting && bd && (
                <div style={{ border: "1px solid rgba(88,166,255,0.18)", borderRadius: 10, overflow: "hidden", marginBottom: 16, background: "rgba(22,27,34,0.95)" }}>

                    {/* Panel header */}
                    <div style={{ background: "rgba(88,166,255,0.07)", padding: "9px 14px", display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "1px solid rgba(88,166,255,0.1)" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                            <div className="pulse" style={{ width: 7, height: 7, borderRadius: "50%", background: "#58a6ff", boxShadow: "0 0 8px #58a6ff" }} />
                            <span style={{ fontSize: 11, fontWeight: 700, color: "#58a6ff", letterSpacing: 1.2 }}>GRADIENT VECTOR · {bd.hospital?.toUpperCase()}</span>
                        </div>
                        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                            <span style={{ fontSize: 9, padding: "2px 7px", background: "rgba(35,134,54,0.12)", color: "#3fb950", border: "1px solid rgba(35,134,54,0.25)", borderRadius: 4, fontWeight: 700 }}>
                                🔒 AES-256 · No PII
                            </span>
                            {bd.severity_signal && (
                                <span style={{ fontSize: 9, padding: "2px 7px", background: `${SEVERITY_COLORS[bd.severity_signal] || "#8b949e"}18`, color: SEVERITY_COLORS[bd.severity_signal] || "#8b949e", border: `1px solid ${SEVERITY_COLORS[bd.severity_signal] || "#8b949e"}44`, borderRadius: 4, fontWeight: 700 }}>
                                    {bd.severity_signal?.toUpperCase()} SIGNAL
                                </span>
                            )}
                        </div>
                    </div>

                    <div style={{ padding: "12px 14px", display: "flex", flexDirection: "column", gap: 12 }}>

                        {/* Node metadata row (no PII) */}
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 8 }}>
                            <div style={{ background: "rgba(88,166,255,0.05)", borderRadius: 6, padding: "6px 10px" }}>
                                <div style={{ fontSize: 8, color: "#8b949e" }}>REGION</div>
                                <div style={{ fontSize: 11, fontWeight: 700, color: "#e6edf3" }}>{bd.region}</div>
                            </div>
                            <div style={{ background: "rgba(88,166,255,0.05)", borderRadius: 6, padding: "6px 10px" }}>
                                <div style={{ fontSize: 8, color: "#8b949e" }}>FOCUS</div>
                                <div style={{ fontSize: 11, fontWeight: 700, color: "#e6edf3" }}>{bd.focus}</div>
                            </div>
                            <div style={{ background: "rgba(188,140,255,0.05)", borderRadius: 6, padding: "6px 10px" }}>
                                <div style={{ fontSize: 8, color: "#8b949e" }}>SAMPLES</div>
                                <div style={{ fontSize: 11, fontWeight: 700, color: "#bc8cff" }}>{bd.num_samples}</div>
                            </div>
                            <div style={{ background: "rgba(63,185,80,0.05)", borderRadius: 6, padding: "6px 10px" }}>
                                <div style={{ fontSize: 8, color: "#8b949e" }}>‖v‖ NORM</div>
                                <div style={{ fontSize: 11, fontWeight: 700, color: "#3fb950" }}>{bd.grad_norm}</div>
                            </div>
                        </div>

                        {/* Node vector heatmap strip */}
                        {bd.node_vector && (
                            <div>
                                <div style={{ fontSize: 9, color: "#8b949e", marginBottom: 5, fontWeight: 600, letterSpacing: 0.8 }}>NODE EMBEDDING VECTOR · 10-DIM (v₀ … v₉)</div>
                                <div style={{ display: "flex", gap: 3 }}>
                                    {bd.node_vector.map((val, i) => {
                                        const intensity = Math.min(1, val / 0.12);
                                        const r = Math.round(88 + intensity * 160);
                                        const g = Math.round(166 - intensity * 60);
                                        const b = 255;
                                        return (
                                            <div key={i} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 3 }}>
                                                <div style={{ width: "100%", height: 28, borderRadius: 3, background: `rgba(${r},${g},${b},${0.3 + intensity * 0.7})`, border: `1px solid rgba(${r},${g},${b},0.3)`, transition: "background 0.5s" }} title={`v${i}=${val}`} />
                                                <div style={{ fontSize: 7, color: "#475569" }}>v{i}</div>
                                                <div style={{ fontSize: 7, color: "#8b949e" }}>{val?.toFixed ? val.toFixed(3) : val}</div>
                                            </div>
                                        );
                                    })}
                                </div>
                            </div>
                        )}

                        {/* Cosine similarity with previous vector */}
                        {similarity !== null && (
                            <div style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 10 }}>
                                <span style={{ color: "#8b949e" }}>Cosine similarity vs. prev node:</span>
                                <span style={{ fontWeight: 700, color: parseFloat(similarity) > 0.8 ? "#3fb950" : parseFloat(similarity) > 0.5 ? "#d29922" : "#f85149" }}>
                                    {similarity}
                                </span>
                                <div style={{ flex: 1, height: 3, background: "rgba(255,255,255,0.05)", borderRadius: 2 }}>
                                    <div style={{ height: "100%", width: `${Math.abs(parseFloat(similarity)) * 100}%`, background: "linear-gradient(90deg, #bc8cff, #58a6ff)", borderRadius: 2 }} />
                                </div>
                            </div>
                        )}

                        {/* Gradient BarChart (named feature weights) */}
                        {gf && gf.length > 0 && (
                            <div>
                                <div style={{ fontSize: 9, color: "#bc8cff", marginBottom: 5, fontWeight: 700, letterSpacing: 0.8 }}>ΔW · CLINICAL FEATURE GRADIENT COMPONENTS</div>
                                <ResponsiveContainer width="100%" height={130}>
                                    <BarChart data={gf} margin={{ top: 0, right: 0, bottom: 0, left: -20 }}>
                                        <CartesianGrid strokeDasharray="2 2" stroke="#21262d" vertical={false} />
                                        <XAxis dataKey="name" tick={{ fontSize: 7, fill: "#8b949e" }} axisLine={false} tickLine={false} interval={0} angle={-28} textAnchor="end" height={36} />
                                        <YAxis tick={{ fontSize: 8, fill: "#8b949e" }} axisLine={false} tickLine={false} domain={[0, 0.12]} />
                                        <Tooltip
                                            contentStyle={{ background: "#161b22", border: "1px solid rgba(88,166,255,0.2)", borderRadius: 6, fontSize: 10 }}
                                            formatter={(val) => [val.toFixed(5), "ΔW component"]}
                                        />
                                        <Bar dataKey="value" fill="url(#gradBarVec)" radius={[3, 3, 0, 0]} animationDuration={500} />
                                        <defs>
                                            <linearGradient id="gradBarVec" x1="0" y1="0" x2="0" y2="1">
                                                <stop offset="0%" stopColor="#bc8cff" stopOpacity={0.95} />
                                                <stop offset="100%" stopColor="#58a6ff" stopOpacity={0.65} />
                                            </linearGradient>
                                        </defs>
                                    </BarChart>
                                </ResponsiveContainer>
                                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9, color: "#8b949e", marginTop: 2 }}>
                                    <span>Gradient derived from anonymised clinical signal — no raw data transmitted</span>
                                    {trainingStatus?.gradient_norm && <span style={{ color: "#bc8cff", fontWeight: 700 }}>‖ΔW‖ = {trainingStatus.gradient_norm}</span>}
                                </div>
                            </div>
                        )}
                    </div>
                </div>
            )}

            {/* LOCAL_TRAINING stage — convergence chart */}
            {isTraining && !isCollecting && (
                <div style={{ border: "1px solid rgba(188,140,255,0.15)", borderRadius: 10, padding: "12px 14px", marginBottom: 16, background: "rgba(22,27,34,0.9)" }}>
                    <div style={{ fontSize: 10, color: "#bc8cff", marginBottom: 8, fontWeight: 700, letterSpacing: 1 }}>FEDAVG AGGREGATION · GLOBAL ΔW CONVERGENCE</div>
                    <ResponsiveContainer width="100%" height={110}>
                        <BarChart data={gf} margin={{ top: 0, right: 0, bottom: 0, left: -20 }}>
                            <CartesianGrid strokeDasharray="2 2" stroke="#21262d" vertical={false} />
                            <XAxis dataKey="name" tick={{ fontSize: 7, fill: "#8b949e" }} axisLine={false} tickLine={false} interval={0} angle={-25} textAnchor="end" height={32} />
                            <YAxis tick={{ fontSize: 8, fill: "#8b949e" }} axisLine={false} tickLine={false} />
                            <Bar dataKey="value" fill="url(#gradBarConv)" radius={[2, 2, 0, 0]} animationDuration={400} />
                            <defs>
                                <linearGradient id="gradBarConv" x1="0" y1="0" x2="0" y2="1">
                                    <stop offset="0%" stopColor="#3fb950" stopOpacity={0.9} />
                                    <stop offset="100%" stopColor="#238636" stopOpacity={0.5} />
                                </linearGradient>
                            </defs>
                        </BarChart>
                    </ResponsiveContainer>
                    <div style={{ fontSize: 9, color: "#8b949e", marginTop: 4 }}>
                        Iter {trainingStatus.message?.includes("iteration 2") ? "2" : "1"}/3 · averaged across all nodes · ‖ΔW‖ = {trainingStatus.gradient_norm}
                    </div>
                </div>
            )}

            {electionAnim && (
                <div style={{ background: "rgba(210,153,34,0.1)", border: "1px solid #d29922", borderRadius: 8, padding: 12, marginBottom: 12 }}>
                    <div style={{ color: "#d29922", fontWeight: 600, fontSize: 13 }}>⚡ Election in progress...</div>
                </div>
            )}

            {recoveryMsg && (
                <div style={{ background: "rgba(35,134,54,0.1)", border: "1px solid #238636", borderRadius: 8, padding: 12, marginBottom: 12 }}>
                    <div style={{ color: "#238636", fontWeight: 600, fontSize: 13 }}>✓ Mid-Round Recovery</div>
                    <div style={{ color: "#8b949e", fontSize: 11, marginTop: 4 }}>{recoveryMsg}</div>
                </div>
            )}

            {termLog.length > 0 && (
                <div style={{ marginTop: 16 }}>
                    <div style={{ fontSize: 11, color: "#8b949e", marginBottom: 8, textTransform: "uppercase", letterSpacing: 0.5 }}>Election Term History</div>
                    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                        {termLog.map((log, i) => (
                            <div key={i} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "7px 12px", background: "rgba(255,255,255,0.03)", borderRadius: 6, borderLeft: "2px solid #bc8cff", fontSize: 12 }}>
                                <div>
                                    <span style={{ color: "#bc8cff", fontWeight: 600 }}>T{log.term}</span>
                                    <span style={{ margin: "0 8px", color: "rgba(255,255,255,0.2)" }}>|</span>
                                    <span style={{ color: "#e6edf3" }}>{nodeStates[log.leader]?.name || log.leader} elected</span>
                                </div>
                                <div style={{ color: "#8b949e", fontSize: 10 }}>{log.ts}</div>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
