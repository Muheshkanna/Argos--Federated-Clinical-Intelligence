import { useState, useEffect, useRef } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine, AreaChart, Area } from "recharts";

const NODE_COLORS = {
    node_1: "#58a6ff",
    node_2: "#bc8cff",
    node_3: "#f85149",
    node_4: "#3fb950",
    node_5: "#d29922",
};

const HOSPITALS = {
    node_1: { name: "London Royal", region: "EU", specialty: "Pulmonology" },
    node_2: { name: "NYC Medical", region: "NA", specialty: "Critical Care" },
    node_3: { name: "Nairobi Regional", region: "AF", specialty: "Infectious" },
    node_4: { name: "Chennai General", region: "AS", specialty: "Cardiology" },
    node_5: { name: "Tokyo University", region: "EA", specialty: "Radiology" },
};

const LOG_TEMPLATES = [
    (n) => `Node ${n}: gradient norm within tolerance (‖ΔW‖ < 0.12)`,
    (n) => `Node ${n}: batch complete — 128 samples encrypted & submitted`,
    (n) => `Node ${n}: local loss decreased by 3.2% this round`,
    (n) => `Node ${n}: weight sync acknowledged by Raft leader`,
    (n) => `Node ${n}: KL divergence stable at 0.0${Math.floor(Math.random() * 9) + 1}`,
    (n) => `Node ${n}: heartbeat OK — latency ${Math.floor(20 + Math.random() * 80)}ms`,
    (n) => `Node ${n}: privacy budget verified — ε = ${(0.5 + Math.random()).toFixed(2)}`,
];

export default function DriftMonitor({ trainingHistory, nodeStates, driftAlerts }) {
    const [liveLog, setLiveLog] = useState([
        { ts: "21:30:01", node: "node_1", text: "Node London Royal: gradient norm within tolerance", level: "ok" },
        { ts: "21:30:04", node: "node_4", text: "Node Chennai General: batch complete — 128 samples encrypted", level: "ok" },
        { ts: "21:30:07", node: "node_3", text: "Node Nairobi Regional: KL divergence elevated — monitoring", level: "warn" },
    ]);
    const [tick, setTick] = useState(0);
    const [nodeLive, setNodeLive] = useState({
        node_1: { drift: 0.04, loss: 0.31, acc: 0.88 },
        node_2: { drift: 0.06, loss: 0.29, acc: 0.90 },
        node_3: { drift: 0.11, loss: 0.38, acc: 0.82 },
        node_4: { drift: 0.05, loss: 0.27, acc: 0.91 },
        node_5: { drift: 0.07, loss: 0.33, acc: 0.87 },
    });
    const logRef = useRef(null);

    // Simulate real-time log feed & node metric updates
    useEffect(() => {
        const interval = setInterval(() => {
            setTick(t => t + 1);
            const nodeIds = Object.keys(HOSPITALS);
            const randomNode = nodeIds[Math.floor(Math.random() * nodeIds.length)];
            const hospName = HOSPITALS[randomNode]?.name || randomNode;
            const template = LOG_TEMPLATES[Math.floor(Math.random() * LOG_TEMPLATES.length)];
            const isWarn = randomNode === "node_3" && Math.random() > 0.4;
            const now = new Date();
            const ts = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}:${String(now.getSeconds()).padStart(2, "0")}`;

            setLiveLog(prev => [{
                ts, node: randomNode,
                text: template(hospName),
                level: isWarn ? "warn" : "ok"
            }, ...prev].slice(0, 25));

            // Update live node metrics with small random walk
            setNodeLive(prev => {
                const updated = { ...prev };
                nodeIds.forEach(nid => {
                    const drift = Math.max(0.01, Math.min(0.30,
                        (prev[nid]?.drift || 0.05) + (Math.random() - 0.48) * 0.008
                        + (nid === "node_3" ? 0.003 : 0)  // node_3 trends up
                    ));
                    const loss = Math.max(0.10, Math.min(0.60, (prev[nid]?.loss || 0.3) + (Math.random() - 0.52) * 0.01));
                    const acc = Math.max(0.70, Math.min(0.98, (prev[nid]?.acc || 0.88) + (Math.random() - 0.48) * 0.005));
                    updated[nid] = { drift: +drift.toFixed(4), loss: +loss.toFixed(4), acc: +acc.toFixed(4) };
                });
                return updated;
            });
        }, 2200);

        return () => clearInterval(interval);
    }, []);

    // Scroll log to top
    useEffect(() => {
        if (logRef.current) logRef.current.scrollTop = 0;
    }, [liveLog]);

    const driftData = trainingHistory.length > 0
        ? trainingHistory.map((round) => {
            const entry = { round: round.round_id };
            Object.keys(HOSPITALS).forEach((nodeId, idx) => {
                entry[nodeId] = nodeLive[nodeId]?.drift || (0.04 + idx * 0.01);
            });
            return entry;
        })
        : Array.from({ length: 12 }, (_, i) => {
            const entry = { round: i + 1 };
            Object.keys(HOSPITALS).forEach((nodeId, idx) => {
                const base = 0.04 + idx * 0.01;
                entry[nodeId] = +(base + (nodeId === "node_3" && i > 7 ? (i - 7) * 0.015 : Math.random() * 0.01)).toFixed(4);
            });
            return entry;
        });

    const activeDriftAlerts = driftAlerts.filter(a => a.alert_triggered);

    return (
        <>
        <style>{`
            @keyframes pulse-warn {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
            }
            @keyframes slideIn {
                from { opacity: 0; transform: translateX(-10px); }
                to { opacity: 1; transform: translateX(0); }
            }
            .log-entry { animation: slideIn 0.35s ease; }
        `}</style>
        <div style={{ display: "grid", gap: 20 }}>

            {/* ─── Top: Drift Alerts ─── */}
            {activeDriftAlerts.length > 0 && (
                <div className="glass-card" style={{ border: "1px solid #f85149", background: "rgba(248,81,73,0.05)", animation: "pulse-warn 2s infinite" }}>
                    {activeDriftAlerts.slice(0, 2).map((alert, i) => (
                        <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: 12, marginBottom: i < activeDriftAlerts.length - 1 ? 12 : 0 }}>
                            <div style={{ fontSize: 20, marginTop: 2 }}>🚨</div>
                            <div>
                                <div style={{ color: "#f85149", fontWeight: 700, fontSize: 13 }}>DRIFT ALERT — {nodeStates[alert.node_id]?.name || alert.node_id}</div>
                                <div style={{ color: "#8b949e", fontSize: 12, marginTop: 2 }}>{alert.message}</div>
                            </div>
                            <div style={{ marginLeft: "auto", fontSize: 10, color: "#f85149", background: "rgba(248,81,73,0.1)", padding: "4px 8px", borderRadius: 4, whiteSpace: "nowrap" }}>ACTIVE ALERT</div>
                        </div>
                    ))}
                </div>
            )}

            {/* ─── Node Status Cards Row ─── */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 12 }}>
                {Object.entries(HOSPITALS).map(([nodeId, info]) => {
                    const live = nodeLive[nodeId] || {};
                    const isAlert = live.drift > 0.15;
                    const color = NODE_COLORS[nodeId];
                    return (
                        <div key={nodeId} className="glass-card" style={{
                            padding: "12px",
                            border: `1px solid ${isAlert ? "rgba(248,81,73,0.4)" : "rgba(255,255,255,0.08)"}`,
                            background: isAlert ? "rgba(248,81,73,0.04)" : "rgba(22,27,34,0.6)",
                            transition: "all 0.5s ease"
                        }}>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 8 }}>
                                <div style={{ width: 8, height: 8, borderRadius: "50%", background: color, boxShadow: isAlert ? `0 0 8px ${color}` : `0 0 4px ${color}`, marginTop: 4 }} />
                                <div style={{ fontSize: 9, color: isAlert ? "#f85149" : "#3fb950", fontWeight: 700 }}>
                                    {isAlert ? "⚠ DRIFT" : "● OK"}
                                </div>
                            </div>
                            <div style={{ fontSize: 11, fontWeight: 700, color: "#e6edf3", marginBottom: 2 }}>{info.name}</div>
                            <div style={{ fontSize: 9, color: "#8b949e", marginBottom: 10 }}>{info.region} · {info.specialty}</div>

                            <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                                <div>
                                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9, marginBottom: 2 }}>
                                        <span style={{ color: "#8b949e" }}>KL Drift</span>
                                        <span style={{ color: isAlert ? "#f85149" : "#e6edf3", fontWeight: 600 }}>{live.drift?.toFixed(3)}</span>
                                    </div>
                                    <div style={{ height: 3, background: "rgba(255,255,255,0.06)", borderRadius: 2 }}>
                                        <div style={{ height: "100%", width: `${Math.min(100, (live.drift || 0) * 600)}%`, background: isAlert ? "#f85149" : color, borderRadius: 2, transition: "width 0.5s" }} />
                                    </div>
                                </div>
                                <div>
                                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9, marginBottom: 2 }}>
                                        <span style={{ color: "#8b949e" }}>Loss</span>
                                        <span style={{ color: "#d29922", fontWeight: 600 }}>{live.loss?.toFixed(3)}</span>
                                    </div>
                                    <div style={{ height: 3, background: "rgba(255,255,255,0.06)", borderRadius: 2 }}>
                                        <div style={{ height: "100%", width: `${Math.min(100, (live.loss || 0) * 170)}%`, background: "#d29922", borderRadius: 2, transition: "width 0.5s" }} />
                                    </div>
                                </div>
                                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9, marginTop: 2 }}>
                                    <span style={{ color: "#8b949e" }}>Accuracy</span>
                                    <span style={{ color: "#3fb950", fontWeight: 700 }}>{((live.acc || 0.88) * 100).toFixed(1)}%</span>
                                </div>
                            </div>
                        </div>
                    );
                })}
            </div>

            {/* ─── Middle: Chart + Live Log ─── */}
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
                {/* KL Divergence Chart */}
                <div className="glass-card">
                    <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 4 }}>KL Divergence · Per Node</div>
                    <div style={{ fontSize: 11, color: "#8b949e", marginBottom: 16 }}>Nairobi Regional trends above threshold after round 9</div>
                    <ResponsiveContainer width="100%" height={220}>
                        <LineChart data={driftData} margin={{ top: 5, right: 10, left: -10, bottom: 5 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#21262d" vertical={false} />
                            <XAxis dataKey="round" stroke="#484f58" tick={{ fontSize: 10 }} axisLine={false} tickLine={false} />
                            <YAxis stroke="#8b949e" tick={{ fontSize: 10 }} domain={[0, 0.35]} axisLine={false} tickLine={false} />
                            <Tooltip
                                contentStyle={{ background: "#161b22", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 11 }}
                                formatter={(val, name) => [val, HOSPITALS[name]?.name || name]}
                            />
                            <ReferenceLine y={0.15} stroke="#f85149" strokeDasharray="6 4" label={{ value: "Alert Threshold", fill: "#f85149", fontSize: 10, position: "right" }} />
                            {Object.keys(HOSPITALS).map(nodeId => (
                                <Line key={nodeId} type="monotone" dataKey={nodeId}
                                    stroke={NODE_COLORS[nodeId]}
                                    strokeWidth={nodeId === "node_3" ? 2.5 : 1.5}
                                    dot={false} activeDot={{ r: 3 }}
                                    animationDuration={400}
                                />
                            ))}
                        </LineChart>
                    </ResponsiveContainer>
                    <div style={{ display: "flex", gap: 12, marginTop: 8, flexWrap: "wrap" }}>
                        {Object.entries(HOSPITALS).map(([nodeId, info]) => (
                            <div key={nodeId} style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "#8b949e" }}>
                                <div style={{ width: 8, height: 2, background: NODE_COLORS[nodeId], borderRadius: 1 }} />
                                {info.name}
                            </div>
                        ))}
                    </div>
                </div>

                {/* Live Event Log */}
                <div className="glass-card" style={{ padding: 0, overflow: "hidden" }}>
                    <div style={{ padding: "14px 16px", borderBottom: "1px solid rgba(255,255,255,0.06)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <div>
                            <div style={{ fontWeight: 600, fontSize: 15 }}>Live Node Event Feed</div>
                            <div style={{ fontSize: 11, color: "#8b949e" }}>Real-time gradient and health monitoring</div>
                        </div>
                        <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11 }}>
                            <div style={{ width: 7, height: 7, borderRadius: "50%", background: "#3fb950", boxShadow: "0 0 6px #3fb950" }} />
                            <span style={{ color: "#3fb950" }}>LIVE</span>
                        </div>
                    </div>
                    <div ref={logRef} style={{ height: 274, overflowY: "auto", padding: "8px 0" }}>
                        {liveLog.map((entry, i) => (
                            <div key={i} className="log-entry" style={{
                                display: "flex", gap: 10, padding: "5px 14px",
                                borderLeft: `2px solid ${entry.level === "warn" ? "#d29922" : NODE_COLORS[entry.node] || "#58a6ff"}`,
                                marginLeft: 10, marginBottom: 4,
                                background: i === 0 ? "rgba(255,255,255,0.03)" : "transparent",
                                transition: "background 0.5s"
                            }}>
                                <span style={{ fontSize: 10, color: "#475569", whiteSpace: "nowrap", marginTop: 1 }}>{entry.ts}</span>
                                <span style={{ fontSize: 11, color: entry.level === "warn" ? "#d29922" : "#e6edf3" }}>{entry.text}</span>
                            </div>
                        ))}
                    </div>
                </div>
            </div>

            {/* ─── Bottom: Per-Node Accuracy Sparklines ─── */}
            <div className="glass-card">
                <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 4 }}>Node Accuracy Convergence</div>
                <div style={{ fontSize: 11, color: "#8b949e", marginBottom: 16 }}>Live per-node accuracy — updates every training round</div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 16 }}>
                    {Object.entries(HOSPITALS).map(([nodeId, info]) => {
                        const live = nodeLive[nodeId] || {};
                        const accPct = ((live.acc || 0.88) * 100).toFixed(1);
                        const color = NODE_COLORS[nodeId];
                        // Fake sparkline from training history + some variation
                        const sparkData = Array.from({ length: 10 }, (_, i) => ({
                            i,
                            v: Math.max(70, Math.min(98, (live.acc || 0.88) * 100 + (i - 5) * 0.5 + Math.random() * 2))
                        }));
                        return (
                            <div key={nodeId} style={{ textAlign: "center" }}>
                                <div style={{ fontSize: 10, color: "#8b949e", marginBottom: 4 }}>{info.name}</div>
                                <ResponsiveContainer width="100%" height={50}>
                                    <AreaChart data={sparkData} margin={{ top: 2, right: 2, bottom: 2, left: 2 }}>
                                        <defs>
                                            <linearGradient id={`sg-${nodeId}`} x1="0" y1="0" x2="0" y2="1">
                                                <stop offset="5%" stopColor={color} stopOpacity={0.4} />
                                                <stop offset="95%" stopColor={color} stopOpacity={0} />
                                            </linearGradient>
                                        </defs>
                                        <Area type="monotone" dataKey="v" stroke={color} strokeWidth={1.5} fill={`url(#sg-${nodeId})`} dot={false} animationDuration={300} />
                                    </AreaChart>
                                </ResponsiveContainer>
                                <div style={{ fontSize: 16, fontWeight: 700, color, marginTop: 2 }}>{accPct}%</div>
                            </div>
                        );
                    })}
                </div>
            </div>

        </div>
        </>
    );
}
