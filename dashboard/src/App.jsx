import { useState } from "react";
import { useGMISSocket } from "./hooks/useGMISSocket";
import WorldMap from "./components/WorldMap";
import TrainingGraph from "./components/TrainingGraph";
import LeaderElection from "./components/LeaderElection";
import DriftMonitor from "./components/DriftMonitor";
import DiagnosticView from "./components/DiagnosticView";
import DriftAlertBanner from "./components/DriftAlertBanner";
import AuditHistory from "./components/AuditHistory";

export default function App() {
    const { nodeStates, raftState, trainingHistory, driftAlerts, raftEvents, trainingStatus, diagnosticCase, connected } = useGMISSocket();
    const [activeTab, setActiveTab] = useState("overview");

    const latestAlert = driftAlerts.find(a => a.alert_triggered);

    return (
        <div style={{ background: "#0a0e14", minHeight: "100vh", color: "#e6edf3", fontFamily: "'Inter', sans-serif" }}>

            {/* Header */}
            <div style={{ background: "#161b22", borderBottom: "1px solid rgba(255,255,255,0.1)", padding: "12px 24px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                    <div style={{ width: 32, height: 32, background: "linear-gradient(135deg, #58a6ff, #bc8cff)", borderRadius: 8 }} />
                    <div>
                        <div style={{ fontWeight: 700, fontSize: 18, letterSpacing: 1 }}>AURALIS · GMIS</div>
                        <div style={{ fontSize: 11, color: "#8b949e" }}>Global Medical Intelligence Swarm · v3.0</div>
                    </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
                    <button
                        onClick={async () => {
                            try {
                                await fetch(`http://${window.location.hostname}:8000/simulate/training`, { method: "POST" });
                            } catch (e) { console.error("Training sim failed:", e); }
                        }}
                        style={{
                            background: "linear-gradient(135deg, #238636, #2ea043)", border: "none", borderRadius: 8,
                            padding: "6px 14px", color: "white", fontSize: 12, fontWeight: 600, cursor: "pointer",
                            display: "flex", alignItems: "center", gap: 6, transition: "transform 0.2s"
                        }}
                        onMouseEnter={(e) => e.currentTarget.style.transform = "scale(1.05)"}
                        onMouseLeave={(e) => e.currentTarget.style.transform = "scale(1)"}
                    >
                        <span>🚀</span> Start Training Swarm
                    </button>
                    <div style={{ fontSize: 13, color: "#8b949e" }}>
                        Round <span style={{ color: "#58a6ff", fontWeight: 600 }}>{raftState.current_round}</span>
                        {" · "}Term <span style={{ color: "#bc8cff", fontWeight: 600 }}>{raftState.current_term}</span>
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12 }}>
                        <div style={{ width: 8, height: 8, borderRadius: "50%", background: connected ? "#238636" : "#f85149", boxShadow: connected ? "0 0 6px #238636" : "none" }} />
                        {connected ? "Live" : "Reconnecting..."}
                    </div>
                </div>
            </div>

            {/* Slim Swarm Status Bar (no patient data — lives in Leader card) */}
            {trainingStatus.status !== "IDLE" && (
                <div style={{ background: "rgba(88,166,255,0.05)", borderBottom: "1px solid rgba(88,166,255,0.1)", padding: "10px 24px" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 20, fontSize: 12 }}>
                        <div style={{ color: "#58a6ff", fontWeight: 600, display: "flex", alignItems: "center", gap: 10 }}>
                            <div className="pulse" style={{ width: 8, height: 8, background: "#58a6ff", borderRadius: "50%" }} />
                            Active Swarm Session · Round {raftState.current_round + 1}
                        </div>
                        <div style={{ display: "flex", alignItems: "center", gap: 12, color: "#8b949e" }}>
                            <span style={{ color: trainingStatus.status === "DATA_COLLECTION" ? "#58a6ff" : (trainingStatus.status !== "IDLE" ? "#238636" : "#8b949e") }}>
                                {trainingStatus.status === "DATA_COLLECTION" ? "⟳" : "✓"} Data Collection
                            </span>
                            <span style={{ color: ["LOCAL_TRAINING","RAFT_SYNC","IDLE"].includes(trainingStatus.status) && trainingStatus.status !== "DATA_COLLECTION" ? (trainingStatus.status === "LOCAL_TRAINING" ? "#58a6ff" : "#238636") : "#8b949e" }}>
                                {trainingStatus.status === "LOCAL_TRAINING" ? "⟳" : (["RAFT_SYNC","IDLE"].includes(trainingStatus.status) ? "✓" : "○")} Local Encrypt
                            </span>
                            <span style={{ color: ["RAFT_SYNC","IDLE"].includes(trainingStatus.status) && !["DATA_COLLECTION","LOCAL_TRAINING"].includes(trainingStatus.status) ? (trainingStatus.status === "RAFT_SYNC" ? "#58a6ff" : "#238636") : "#8b949e" }}>
                                {trainingStatus.status === "RAFT_SYNC" ? "⟳" : (trainingStatus.status === "IDLE" ? "✓" : "○")} Raft Sync
                            </span>
                        </div>
                        {trainingStatus.gradient_norm && (
                            <div style={{ background: "rgba(188,140,255,0.1)", border: "1px solid rgba(188,140,255,0.2)", borderRadius: 6, padding: "3px 10px", fontSize: 11, color: "#bc8cff", fontWeight: 600 }}>
                                ‖ΔW‖ = {trainingStatus.gradient_norm}
                            </div>
                        )}
                        <div style={{ flex: 1, textAlign: "right", fontStyle: "italic", opacity: 0.75, color: "#58a6ff", fontSize: 11 }}>
                            {trainingStatus.message}
                        </div>
                    </div>
                </div>
            )}

            {latestAlert && <DriftAlertBanner alert={latestAlert} />}

            {/* Tab Navigation */}
            <div style={{ display: "flex", borderBottom: "1px solid rgba(255,255,255,0.1)", padding: "0 24px", background: "#0a0e14" }}>
                {[
                    ["overview", "Overview"],
                    ["election", "Leader Election"],
                    ["drift", "Drift Monitor"],
                    ["diagnostic", "Diagnostic View"],
                    ["audit", "Audit History"],
                ].map(([key, label]) => (
                    <button key={key} onClick={() => setActiveTab(key)} style={{
                        padding: "10px 20px", border: "none", background: "none", cursor: "pointer",
                        color: activeTab === key ? "#58a6ff" : "#8b949e",
                        borderBottom: activeTab === key ? "2px solid #58a6ff" : "2px solid transparent",
                        fontSize: 14, fontWeight: activeTab === key ? 600 : 400,
                    }}>
                        {label}
                    </button>
                ))}
            </div>

            {/* Tab Content */}
            <div className="dashboard-grid">
                {activeTab === "overview" && (
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, gridColumn: "span 2" }}>
                        <div style={{ gridColumn: "1 / -1" }}>
                            <WorldMap nodeStates={nodeStates} raftState={raftState} />
                        </div>
                        <TrainingGraph trainingHistory={trainingHistory} raftState={raftState} />
                        <LeaderElection raftState={raftState} raftEvents={raftEvents} nodeStates={nodeStates} trainingStatus={trainingStatus} />
                    </div>
                )}
                {activeTab === "election" && <div style={{ gridColumn: "span 2" }}><LeaderElection raftState={raftState} raftEvents={raftEvents} nodeStates={nodeStates} trainingStatus={trainingStatus} /></div>}
                {activeTab === "drift" && <div style={{ gridColumn: "span 2" }}><DriftMonitor trainingHistory={trainingHistory} nodeStates={nodeStates} driftAlerts={driftAlerts} /></div>}
                {activeTab === "diagnostic" && <div style={{ gridColumn: "span 2" }}><DiagnosticView diagnosticCase={diagnosticCase} nodeStates={nodeStates} raftState={raftState} /></div>}
                {activeTab === "audit" && <div style={{ gridColumn: "span 2" }}><AuditHistory /></div>}
            </div>
        </div>
    );
}
