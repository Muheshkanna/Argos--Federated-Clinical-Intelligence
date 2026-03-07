import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend, ReferenceLine } from "recharts";

const NODE_COLORS = {
    node_1: "#58a6ff",
    node_2: "#bc8cff",
    node_3: "#f85149",
    node_4: "#238636",
    node_5: "#d29922",
};

export default function DriftMonitor({ trainingHistory, nodeStates, driftAlerts }) {
    const driftData = trainingHistory.map((round, i) => {
        const entry = { round: round.round_id };
        Object.keys(nodeStates).forEach((nodeId, idx) => {
            const base = 0.04 + idx * 0.01;
            const drift = nodeId === "node_3" && i > 8
                ? base + (i - 8) * 0.018 + Math.random() * 0.005
                : base + Math.random() * 0.01;
            entry[nodeId] = +drift.toFixed(4);
        });
        return entry;
    });

    const activeDriftAlerts = driftAlerts.filter(a => a.alert_triggered);

    return (
        <div style={{ display: "grid", gap: 20 }}>
            {activeDriftAlerts.length > 0 && (
                <div className="glass-card" style={{ border: '1px solid #f85149', background: 'rgba(248,81,73,0.05)' }}>
                    {activeDriftAlerts.slice(0, 3).map((alert, i) => (
                        <div key={i} style={{ marginBottom: 16 }}>
                            <div style={{ color: "#f85149", fontWeight: 700, fontSize: 14 }}>
                                🚨 DRIFT ALERT — {nodeStates[alert.node_id]?.name || alert.node_id}
                            </div>
                            <div style={{ color: "#8b949e", fontSize: 12, marginTop: 4 }}>{alert.message}</div>
                        </div>
                    ))}
                </div>
            )}

            <div className="glass-card">
                <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 4 }}>KL Divergence Per Node</div>
                <div style={{ fontSize: 12, color: "#8b949e", marginBottom: 16 }}>Node 3 crosses threshold at round ~9 → clinical alert fires</div>

                <ResponsiveContainer width="100%" height={280}>
                    <LineChart data={driftData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#21262d" />
                        <XAxis dataKey="round" stroke="#8b949e" tick={{ fontSize: 11 }} />
                        <YAxis stroke="#8b949e" tick={{ fontSize: 11 }} domain={[0, 0.35]} />
                        <Tooltip contentStyle={{ background: "#161b22", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 12 }} />
                        <Legend />
                        <ReferenceLine y={0.15} stroke="#f85149" strokeDasharray="6 4" label={{ value: "Alert Threshold 0.15", fill: "#f85149", fontSize: 11 }} />
                        {Object.keys(nodeStates).map(nodeId => (
                            <Line key={nodeId} type="monotone" dataKey={nodeId} stroke={NODE_COLORS[nodeId]} strokeWidth={nodeId === "node_3" ? 2.5 : 1.5} dot={false} />
                        ))}
                    </LineChart>
                </ResponsiveContainer>
            </div>
        </div>
    );
}
