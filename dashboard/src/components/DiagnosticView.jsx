import { useState } from "react";

const DEMO_CASE = {
    id: "CASE_20240307_001",
    nodeId: "node_3",
    hospital: "Nairobi Regional Hospital",
    confidence: 0.59,
    baseline: 0.82,
    diagnosis: "Consolidation (Pneumonia pattern)",
    differential: [
        { label: "Community-acquired Pneumonia", prob: 0.59 },
        { label: "Pulmonary Consolidation", prob: 0.24 },
        { label: "Normal Variant", prob: 0.17 },
    ],
    shap_features: [
        { feature: "Lower-right opacity", value: +0.34 },
        { feature: "Fever >38.5°C", value: +0.21 },
        { feature: "Elevated CRP", value: +0.18 },
        { feature: "Respiratory rate >24", value: +0.12 },
        { feature: "SpO2 < 92%", value: +0.09 },
    ],
    alert: "Below confidence baseline (82%). Drift alert active on this node. Specialist review recommended.",
};

export default function DiagnosticView() {
    const [submitted, setSubmitted] = useState(false);

    const handleDecision = async (type) => {
        await fetch(`http://${window.location.hostname}:8000/physician_decision`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                case_id: DEMO_CASE.id,
                decision: type,
                physician_id: "DR_DEMO_001",
            })
        });
        setSubmitted(true);
    };

    return (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, maxWidth: 1100 }}>
            {/* Left: X-ray Simulation */}
            <div className="glass-card">
                <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 4 }}>Chest X-Ray · GradCAM Overlay</div>
                <div style={{ fontSize: 12, color: "#8b949e", marginBottom: 16 }}>{DEMO_CASE.hospital}</div>
                <div style={{
                    height: 280, background: "#0a0e14", borderRadius: 8,
                    display: "flex", alignItems: "center", justifyContent: "center",
                    border: "1px solid rgba(255,255,255,0.1)", position: "relative", overflow: "hidden",
                }}>
                    <div style={{ textAlign: "center", color: "#475569" }}>
                        <div style={{ fontSize: 48, marginBottom: 8 }}>🫁</div>
                        <div style={{ fontSize: 12 }}>GradCAM heatmap overlay</div>
                        <div style={{ fontSize: 11, marginTop: 4, color: "#f85149" }}>⬤ Anomalous region identified</div>
                    </div>
                    <div style={{
                        position: "absolute", bottom: 60, right: 70,
                        width: 80, height: 80, borderRadius: "50%",
                        background: "radial-gradient(circle, rgba(248,81,73,0.5) 0%, rgba(248,81,73,0) 70%)",
                        pointerEvents: "none",
                    }} />
                </div>

                <div style={{ marginTop: 16, display: "flex", justifyContent: "space-between" }}>
                    <div>
                        <div style={{ fontSize: 11, color: "#8b949e" }}>AI CONFIDENCE</div>
                        <div style={{ fontSize: 26, fontWeight: 700, color: DEMO_CASE.confidence < DEMO_CASE.baseline ? "#d29922" : "#238636" }}>
                            {(DEMO_CASE.confidence * 100).toFixed(0)}%
                        </div>
                    </div>
                    <div style={{ textAlign: "right" }}>
                        <div style={{ fontSize: 11, color: "#8b949e" }}>BASELINE</div>
                        <div style={{ fontSize: 26, fontWeight: 700, color: "#475569" }}>{(DEMO_CASE.baseline * 100).toFixed(0)}%</div>
                    </div>
                </div>
            </div>

            {/* Right: SHAP Features & Decisions */}
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                <div className="glass-card">
                    <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 12 }}>SHAP Feature Attribution</div>
                    {DEMO_CASE.shap_features.map((item, i) => (
                        <div key={i} style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 8 }}>
                            <span style={{ color: "#8b949e" }}>{item.feature}</span>
                            <span style={{ fontWeight: 600, color: "#58a6ff" }}>+{item.value.toFixed(2)}</span>
                        </div>
                    ))}
                </div>

                <div className="glass-card">
                    <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 16 }}>Physician Decision Required</div>
                    {!submitted ? (
                        <div style={{ display: "flex", gap: 10 }}>
                            <button onClick={() => handleDecision('accept')} style={{ flex: 1, padding: "10px", borderRadius: 8, background: "#238636", color: "white", border: "none" }}>✓ Accept</button>
                            <button onClick={() => handleDecision('modify')} style={{ flex: 1, padding: "10px", borderRadius: 8, background: "#d29922", color: "white", border: "none" }}>✎ Modify</button>
                            <button onClick={() => handleDecision('reject')} style={{ flex: 1, padding: "10px", borderRadius: 8, background: "#f85149", color: "white", border: "none" }}>✕ Reject</button>
                        </div>
                    ) : (
                        <div style={{ background: "rgba(35,134,54,0.1)", border: "1px solid #238636", borderRadius: 8, padding: 12, textAlign: "center", color: "#238636" }}>
                            Decision logged to audit trail.
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
