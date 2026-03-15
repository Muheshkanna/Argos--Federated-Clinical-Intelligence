import { useState, useEffect } from "react";

const DEMO_CASE = {
    id: "CASE_20240307_001",
    nodeId: "node_3",
    hospital: "Nairobi Regional Hospital",
    confidence: 0.59,
    baseline: 0.82,
    severity: "Severe",
    diagnosis: "Pulmonary TB + HIV Co-infection",
    history: "HIV positive (CD4: 180 cells/μL), defaulted on ART 4 months ago",
    imaging: "Upper lobe consolidation with cavitation, bilateral perilar adenopathy",
    symptoms: ["Profuse Night Sweats", "8kg Weight Loss", "Haemoptysis"],
    medications: ["Isoniazid 300mg OD", "Ethambutol 800mg OD", "Pyrazinamide 1.5g OD"],
    vitals: { HR: 118, BP: "96/58", RR: 26, Temp: 40.2, SpO2: 88, GCS: 14 },
    labs: { WBC: 2.4, CRP: 188, Hb: 7.9, Platelets: 62, Creatinine: 1.8, Na: 127 },
    differential: [
        { label: "Pulmonary TB", prob: 0.59 },
        { label: "Pulmonary Consolidation", prob: 0.24 },
        { label: "Normal Variant", prob: 0.17 },
    ],
    shap_features: [
        { feature: "Lower-right opacity", value: +0.34 },
        { feature: "Haemoptysis", value: +0.21 },
        { feature: "SpO2 (88%)", value: +0.18 },
    ],
    alert: "Below confidence baseline (82%). Drift alert active on this node. Specialist review recommended.",
};


export default function DiagnosticView({ diagnosticCase, nodeStates, raftState }) {
    const [submitted, setSubmitted] = useState(false);
    const [currentCase, setCurrentCase] = useState({
        id: "CASE_INIT",
        hospital: nodeStates[raftState.current_leader]?.name || "Global Swarm",
        confidence: 0.89,
        baseline: 0.82,
        severity: "Moderate",
        diagnosis: "Normal / Healthy (Consensus)",
        history: "No significant past medical history",
        imaging: "Clear lung fields bilaterally, normal cardiac silhouette",
        symptoms: ["Asymptomatic screening"],
        medications: ["None current"],
        vitals: { HR: 74, BP: "118/76", RR: 16, Temp: 36.9, SpO2: 98, GCS: 15 },
        labs: { WBC: 6.2, CRP: 4, Hb: 14.1, Platelets: 230, Creatinine: 0.9, Na: 140 },
        differential: [
            { label: "Normal / Healthy", prob: 0.89 },
            { label: "Early Infiltrate", prob: 0.07 },
            { label: "Artefact", prob: 0.04 },
        ],
        shap_features: [
            { feature: "Clear lung fields", value: +0.45 },
            { feature: "Normal heart size", value: +0.22 },
            { feature: "No pleural effusion", value: +0.18 },
        ],
    });


    // Update case when props change
    useEffect(() => {
        if (diagnosticCase) {
            setCurrentCase(prev => ({
                ...prev,
                ...diagnosticCase,
                id: `CASE_${Date.now()}`
            }));
            setSubmitted(false);
        }
    }, [diagnosticCase]);

    // Handle leader change context
    useEffect(() => {
        if (!diagnosticCase && raftState.current_leader) {
             setCurrentCase(prev => ({
                 ...prev,
                 hospital: nodeStates[raftState.current_leader]?.name || "Global Swarm",
             }));
        }
    }, [raftState.current_leader, nodeStates]);

    const handleDecision = async (type) => {
        await fetch(`http://${window.location.hostname}:8000/physician_decision`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                case_id: currentCase.id,
                decision: type,
                physician_id: "DR_DEMO_001",
            })
        });
        setSubmitted(true);
    };

    return (
        <>
        <style>{`
            @keyframes scan {
                0% { top: 0; }
                100% { top: 100%; }
            }
            .scan-line {
                position: absolute;
                width: 100%;
                height: 2px;
                background: rgba(88,166,255,0.5);
                box-shadow: 0 0 10px #58a6ff;
                z-index: 10;
                animation: scan 3s linear infinite;
            }
        `}</style>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, maxWidth: 1100 }}>
            <div className="glass-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
                    <div>
                        <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 4 }}>Chest X-Ray · Swarm Analysis</div>
                        <div style={{ fontSize: 12, color: "#8b949e" }}>{currentCase.hospital}</div>
                    </div>
                    <div style={{ fontSize: 10, padding: "4px 8px", background: "rgba(88,166,255,0.1)", borderRadius: 4, color: "#58a6ff", border: "1px solid rgba(88,166,255,0.2)" }}>
                        FEDERATED ANALYSIS
                    </div>
                </div>

                <div style={{
                    height: 320, background: "#0a0e14", borderRadius: 8,
                    display: "flex", alignItems: "center", justifyContent: "center",
                    border: "1px solid rgba(255,255,255,0.1)", position: "relative", overflow: "hidden",
                }}>
                    {diagnosticCase?.image_url ? (
                        <img 
                            src={`http://${window.location.hostname}:8000/data/images/${diagnosticCase.image_url}`} 
                            style={{ width: "100%", height: "100%", objectFit: "cover", opacity: 0.8 }} 
                            alt="X-ray"
                        />
                    ) : (
                        <div style={{ textAlign: "center", color: "#475569" }}>
                            <div style={{ fontSize: 48, marginBottom: 8 }}>🫁</div>
                            <div style={{ fontSize: 12 }}>Waiting for Leader Case...</div>
                        </div>
                    )}
                    <div className="scan-line" />
                    {/* Anomaly Highlight Overlay */}
                    <div style={{
                        position: "absolute", top: "40%", left: "30%",
                        width: 100, height: 100, borderRadius: "50%",
                        background: "radial-gradient(circle, rgba(248,81,73,0.25) 0%, transparent 70%)",
                        border: "1px dashed rgba(248,81,73,0.4)"
                    }} />
                </div>

                <div style={{ marginTop: 16, display: "flex", justifyContent: "space-between" }}>
                    <div>
                        <div style={{ fontSize: 11, color: "#8b949e" }}>SWARM CONFIDENCE</div>
                        <div style={{ fontSize: 26, fontWeight: 700, color: currentCase.confidence < currentCase.baseline ? "#d29922" : "#238636" }}>
                            {(currentCase.confidence * 100).toFixed(0)}%
                        </div>
                    </div>
                    <div style={{ textAlign: "right" }}>
                        <div style={{ fontSize: 11, color: "#8b949e" }}>BASELINE</div>
                        <div style={{ fontSize: 26, fontWeight: 700, color: "#475569" }}>{(currentCase.baseline * 100).toFixed(0)}%</div>
                    </div>
                </div>
            </div>

            {/* Right: Clinical Data & Attributes */}
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>

                {/* Patient Clinical Profile */}
                <div className="glass-card">
                    <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 10, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <span>Patient Clinical Profile</span>
                        <span style={{ fontSize: 9, padding: "2px 8px", borderRadius: 4, background: currentCase.severity === "Critical" ? "rgba(248,81,73,0.1)" : currentCase.severity === "Severe" ? "rgba(210,153,34,0.1)" : "rgba(88,166,255,0.1)", color: currentCase.severity === "Critical" ? "#f85149" : currentCase.severity === "Severe" ? "#d29922" : "#58a6ff", fontWeight: 700 }}>{currentCase.severity?.toUpperCase() || "ACTIVE"}</span>
                    </div>

                    {/* Diagnosis */}
                    <div style={{ background: "rgba(248,81,73,0.07)", border: "1px solid rgba(248,81,73,0.15)", borderRadius: 8, padding: "8px 12px", marginBottom: 10 }}>
                        <div style={{ fontSize: 9, color: "#8b949e", marginBottom: 2 }}>PRELIMINARY DIAGNOSIS</div>
                        <div style={{ fontSize: 13, fontWeight: 700, color: "#e6edf3" }}>{currentCase.diagnosis}</div>
                    </div>

                    {/* 6-Vitals Grid */}
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 5, marginBottom: 10 }}>
                        {[
                            { label: "HR", value: currentCase.vitals?.HR, unit: "bpm", alert: currentCase.vitals?.HR > 100 },
                            { label: "BP", value: currentCase.vitals?.BP, unit: "", alert: false },
                            { label: "RR", value: currentCase.vitals?.RR, unit: "/m", alert: currentCase.vitals?.RR > 20 },
                            { label: "SpO2", value: currentCase.vitals?.SpO2 ? `${currentCase.vitals.SpO2}%` : "—", unit: "", alert: currentCase.vitals?.SpO2 < 92 },
                            { label: "TEMP", value: currentCase.vitals?.Temp ? `${currentCase.vitals.Temp}°` : "—", unit: "C", alert: currentCase.vitals?.Temp > 38.5 },
                            { label: "GCS", value: currentCase.vitals?.GCS || "—", unit: "/15", alert: currentCase.vitals?.GCS < 14 },
                        ].map(v => (
                            <div key={v.label} style={{ background: "rgba(88,166,255,0.06)", borderRadius: 5, padding: "5px 3px", textAlign: "center" }}>
                                <div style={{ fontSize: 8, color: "#8b949e" }}>{v.label}</div>
                                <div style={{ fontSize: 11, fontWeight: 700, color: v.alert ? "#f85149" : "#e6edf3" }}>{v.value || "—"}</div>
                                <div style={{ fontSize: 7, color: "#475569" }}>{v.unit}</div>
                            </div>
                        ))}
                    </div>

                    {/* Labs */}
                    {currentCase.labs && (
                        <div style={{ marginBottom: 10 }}>
                            <div style={{ fontSize: 9, color: "#8b949e", marginBottom: 5, fontWeight: 600, letterSpacing: 0.8 }}>LABORATORY</div>
                            <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 5 }}>
                                {[
                                    { k: "WBC", v: currentCase.labs.WBC, u: "×10³", alert: currentCase.labs.WBC > 11 || currentCase.labs.WBC < 4 },
                                    { k: "CRP", v: currentCase.labs.CRP, u: "mg/L", alert: currentCase.labs.CRP > 50 },
                                    { k: "Hb", v: currentCase.labs.Hb, u: "g/dL", alert: currentCase.labs.Hb < 12 },
                                    { k: "PLT", v: currentCase.labs.Platelets, u: "×10³", alert: currentCase.labs.Platelets < 100 },
                                    { k: "Cr", v: currentCase.labs.Creatinine, u: "mg/dL", alert: currentCase.labs.Creatinine > 1.2 },
                                    { k: "Na", v: currentCase.labs.Na, u: "mmol", alert: currentCase.labs.Na < 135 || currentCase.labs.Na > 145 },
                                ].map(l => (
                                    <div key={l.k} style={{ background: "rgba(248,81,73,0.05)", borderRadius: 5, padding: "5px 3px", textAlign: "center" }}>
                                        <div style={{ fontSize: 8, color: "#8b949e" }}>{l.k}</div>
                                        <div style={{ fontSize: 11, fontWeight: 700, color: l.alert ? "#f85149" : "#3fb950" }}>{l.v ?? "—"}</div>
                                        <div style={{ fontSize: 7, color: "#475569" }}>{l.u}</div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Feature Weights */}
                    <div style={{ fontSize: 9, color: "#8b949e", marginBottom: 5, fontWeight: 600, letterSpacing: 0.5 }}>CONTRIBUTING FEATURES</div>
                    {currentCase.shap_features.map((item, i) => (
                        <div key={i} style={{ marginBottom: 7 }}>
                            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 3 }}>
                                <span style={{ color: "#e6edf3" }}>{item.feature}</span>
                                <span style={{ fontWeight: 700, color: "#58a6ff" }}>+{item.value.toFixed(2)}</span>
                            </div>
                            <div style={{ height: 3, background: "rgba(255,255,255,0.06)", borderRadius: 2 }}>
                                <div style={{ height: "100%", width: `${item.value * 300}%`, background: "linear-gradient(90deg, #58a6ff, #bc8cff)", borderRadius: 2, transition: "width 0.6s ease" }} />
                            </div>
                        </div>
                    ))}
                </div>

                {/* Differential Diagnosis */}
                {(currentCase.differential?.length > 0) && (
                    <div className="glass-card" style={{ padding: "12px 14px" }}>
                        <div style={{ fontSize: 11, fontWeight: 600, color: "#8b949e", marginBottom: 8, letterSpacing: 0.5 }}>DIFFERENTIAL DIAGNOSIS</div>
                        {currentCase.differential.map((d, i) => (
                            <div key={i} style={{ marginBottom: 8 }}>
                                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 3 }}>
                                    <span style={{ color: i === 0 ? "#e6edf3" : "#8b949e" }}>{d.label}</span>
                                    <span style={{ fontWeight: 700, color: i === 0 ? "#f85149" : "#8b949e" }}>{(d.prob * 100).toFixed(0)}%</span>
                                </div>
                                <div style={{ height: 3, background: "rgba(255,255,255,0.06)", borderRadius: 2 }}>
                                    <div style={{ height: "100%", width: `${d.prob * 100}%`, background: i === 0 ? "#f85149" : "rgba(255,255,255,0.15)", borderRadius: 2, transition: "width 0.6s" }} />
                                </div>
                            </div>
                        ))}
                    </div>
                )}

                {/* Clinical History + Imaging + Medications row */}
                <div className="glass-card" style={{ padding: "12px 14px" }}>
                    <div style={{ fontSize: 11, fontWeight: 600, color: "#8b949e", marginBottom: 8 }}>CLINICAL NOTES</div>
                    {currentCase.history && (
                        <div style={{ fontSize: 10, color: "#8b949e", marginBottom: 6, borderLeft: "2px solid #58a6ff", paddingLeft: 8 }}>
                            <span style={{ color: "#58a6ff", fontWeight: 700, marginRight: 4, fontSize: 8 }}>PMH</span>{currentCase.history}
                        </div>
                    )}
                    {currentCase.imaging && (
                        <div style={{ fontSize: 10, color: "#bc8cff", marginBottom: 6, borderLeft: "2px solid #bc8cff", paddingLeft: 8 }}>
                            <span style={{ fontWeight: 700, marginRight: 4, fontSize: 8 }}>IMG</span>{currentCase.imaging}
                        </div>
                    )}
                    {currentCase.medications?.length > 0 && (
                        <div style={{ marginTop: 6 }}>
                            <div style={{ fontSize: 8, color: "#8b949e", fontWeight: 700, marginBottom: 4, letterSpacing: 0.8 }}>MEDICATIONS</div>
                            <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
                                {currentCase.medications.map((m, i) => (
                                    <div key={i} style={{ fontSize: 10, color: "#e6edf3", background: "rgba(255,255,255,0.03)", borderRadius: 4, padding: "3px 8px" }}>💊 {m}</div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>

                {/* Vital Trend Sparkline */}
                <div className="glass-card" style={{ padding: "12px" }}>
                    <div style={{ fontSize: 11, color: "#8b949e", marginBottom: 8, fontWeight: 600 }}>VITAL TRENDS · Last 24h</div>
                    <div style={{ display: "flex", alignItems: "flex-end", gap: 3, height: 30, background: "rgba(0,0,0,0.2)", padding: 4, borderRadius: 4 }}>
                        {[...Array(18)].map((_, i) => (
                            <div key={i} style={{ flex: 1, height: `${30 + Math.random() * 70}%`, background: "#cf222e", borderRadius: 1 }} />
                        ))}
                    </div>
                    <div style={{ fontSize: 9, color: "#8b949e", marginTop: 4 }}>Heart Rate Variability</div>
                </div>

                <div className="glass-card">
                    <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 16 }}>Physician Verification</div>
                    {!submitted ? (
                        <div style={{ display: "flex", gap: 10 }}>
                            <button onClick={() => handleDecision('accept')} style={{ flex: 1, padding: "10px", borderRadius: 8, background: "#238636", color: "white", border: "none", cursor: "pointer" }}>✓ Accept</button>
                            <button onClick={() => handleDecision('modify')} style={{ flex: 1, padding: "10px", borderRadius: 8, background: "#d29922", color: "white", border: "none", cursor: "pointer" }}>✎ Modify</button>
                            <button onClick={() => handleDecision('reject')} style={{ flex: 1, padding: "10px", borderRadius: 8, background: "#f85149", color: "white", border: "none", cursor: "pointer" }}>✕ Reject</button>
                        </div>
                    ) : (
                        <div style={{ background: "rgba(35,134,54,0.1)", border: "1px solid #238636", borderRadius: 8, padding: 12, textAlign: "center", color: "#238636" }}>
                            Decision logged to Swarm Audit.
                        </div>
                    )}
                </div>
            </div>
        </div>
        </>
    );
}
