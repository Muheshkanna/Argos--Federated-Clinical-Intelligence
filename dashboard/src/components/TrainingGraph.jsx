import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, AreaChart, Area } from "recharts";

export default function TrainingGraph({ trainingHistory, raftState }) {
    const chartData = trainingHistory.length > 0
        ? trainingHistory.map(r => ({
            round: r.round_id,
            accuracy: r.global_accuracy <= 1.0 ? +(r.global_accuracy * 100).toFixed(1) : +r.global_accuracy.toFixed(1),
            grad: +(r.gradient_magnitude || 0.05).toFixed(4),
            loss: +r.global_loss.toFixed(4),
        }))
        : Array.from({ length: 12 }, (_, i) => ({
            round: i + 1,
            accuracy: 65 + i * 2.2 + Math.random() * 1.5,
            grad: 0.08 - i * 0.004 + Math.random() * 0.01,
            loss: 0.85 - i * 0.045
        }));

    const lastGrad = chartData.length > 0 ? chartData[chartData.length - 1].grad : 0;
    const prevGrad = chartData.length > 1 ? chartData[chartData.length - 2].grad : lastGrad;
    const gradDelta = ((lastGrad - prevGrad) / (prevGrad || 1) * 100).toFixed(1);

    return (
        <div className="glass-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 20 }}>
                <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: 15 }}>Mathematical Gradient & Accuracy</div>
                    <div style={{ fontSize: 11, color: "#8b949e", marginTop: 2, display: "flex", gap: 12 }}>
                        <span>Round {raftState.current_round}</span>
                        <span style={{ color: gradDelta < 0 ? "#238636" : "#d29922" }}>
                            ΔW: {gradDelta}% convergence
                        </span>
                    </div>
                </div>
                <div style={{ textAlign: "right" }}>
                    <div style={{ fontSize: 24, fontWeight: 700, color: "#58a6ff" }}>
                        {chartData.length > 0 ? chartData[chartData.length - 1].accuracy.toFixed(1) : "–"}%
                    </div>
                    <div style={{ fontSize: 10, color: "#8b949e", textTransform: "uppercase", letterSpacing: 0.5 }}>Global Accuracy</div>
                </div>
            </div>

            <ResponsiveContainer width="100%" height={220}>
                <LineChart data={chartData} margin={{ top: 5, right: 10, left: -20, bottom: 5 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#21262d" vertical={false} />
                    <XAxis dataKey="round" stroke="#484f58" tick={{ fontSize: 10 }} axisLine={false} tickLine={false} />
                    <YAxis yAxisId="left" stroke="#8b949e" tick={{ fontSize: 10 }} domain={[50, 100]} axisLine={false} tickLine={false} />
                    <YAxis yAxisId="right" orientation="right" stroke="#bc8cff" tick={{ fontSize: 10 }} domain={[0, 0.1]} axisLine={false} tickLine={false} />
                    <Tooltip
                        contentStyle={{ background: "#161b22", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 11 }}
                        itemStyle={{ padding: "2px 0" }}
                    />
                    <Line yAxisId="left" type="monotone" dataKey="accuracy" stroke="#58a6ff" strokeWidth={3} dot={{ r: 0 }} activeDot={{ r: 4 }} animationDuration={300} />
                    <Line yAxisId="right" type="stepAfter" dataKey="grad" stroke="#bc8cff" strokeWidth={2} strokeDasharray="5 5" dot={false} name="Gradient ΔW" />
                </LineChart>
            </ResponsiveContainer>

            <div style={{ marginTop: 12, display: "flex", gap: 24 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 10, color: "#8b949e" }}>
                    <div style={{ width: 10, height: 3, background: "#58a6ff" }} /> Model Performance
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 10, color: "#8b949e" }}>
                    <div style={{ width: 10, height: 3, background: "#bc8cff", borderBottom: "1px dashed #bc8cff" }} /> Mathematical Weight Δ
                </div>
            </div>
        </div>
    );
}
