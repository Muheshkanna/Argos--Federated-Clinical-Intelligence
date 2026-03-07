import { useEffect, useState } from "react";

export default function LeaderElection({ raftState, raftEvents, nodeStates }) {
    const [electionAnim, setElectionAnim] = useState(false);
    const [recoveryMsg, setRecoveryMsg] = useState(null);
    const [termLog, setTermLog] = useState([]);

    useEffect(() => {
        const latestEvent = raftEvents[0];
        if (!latestEvent) return;

        if (latestEvent.event_type === "election_start") {
            setElectionAnim(true);
            setTimeout(() => setElectionAnim(false), 2500);
        }
        if (latestEvent.event_type === "election_complete") {
            setTermLog(prev => [{
                term: latestEvent.term,
                leader: latestEvent.new_leader,
                duration: latestEvent.election_duration_ms,
                ts: new Date().toLocaleTimeString(),
            }, ...prev].slice(0, 10));
        }
        if (latestEvent.event_type === "round_resume") {
            setRecoveryMsg(`Round ${latestEvent.round_id} resumed — ${latestEvent.gradients_recovered} gradients recovered from cache. Zero compute wasted.`);
            setTimeout(() => setRecoveryMsg(null), 8000);
        }
    }, [raftEvents]);

    const simulateFailure = async () => {
        await fetch(`http://${window.location.hostname}:8000/raft_event`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                event_type: "leader_failure",
                node_id: raftState.current_leader,
                term: raftState.current_term,
            })
        });
        setTimeout(async () => {
            const nodes = Object.keys(nodeStates).filter(n => n !== raftState.current_leader);
            const newLeader = nodes[Math.floor(Math.random() * nodes.length)];
            await fetch(`http://${window.location.hostname}:8000/raft_event`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    event_type: "election_complete",
                    node_id: newLeader,
                    new_leader: newLeader,
                    term: raftState.current_term + 1,
                    election_duration_ms: 1247,
                })
            });
        }, 1500);
    };

    return (
        <div className="glass-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
                <div>
                    <div style={{ fontWeight: 600, fontSize: 15 }}>Raft Leader Election</div>
                    <div style={{ fontSize: 12, color: "#8b949e" }}>Dynamic · No single point of failure</div>
                </div>
                <button
                    onClick={simulateFailure}
                    style={{
                        padding: "8px 16px", borderRadius: 8, border: "none", cursor: "pointer",
                        background: "#f85149", color: "white", fontSize: 12, fontWeight: 600,
                    }}
                >
                    ⚡ Simulate Node Failure
                </button>
            </div>

            <div style={{
                background: "#0a0e14", borderRadius: 10, padding: 16, marginBottom: 16,
                border: `1px solid ${raftState.election_in_progress ? "#d29922" : "rgba(255,255,255,0.1)"}`,
                transition: "border-color 0.3s",
            }}>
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

                <div style={{ marginTop: 12 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "#8b949e", marginBottom: 4 }}>
                        <span>Round {raftState.current_round} · Gradient collection</span>
                        <span>{raftState.gradients_collected}/{raftState.total_nodes}</span>
                    </div>
                    <div style={{ height: 6, background: "rgba(255,255,255,0.1)", borderRadius: 3, overflow: "hidden" }}>
                        <div style={{
                            height: "100%", borderRadius: 3,
                            background: "linear-gradient(90deg, #58a6ff, #bc8cff)",
                            width: `${(raftState.gradients_collected / (raftState.total_nodes || 1)) * 100}%`,
                            transition: "width 0.4s",
                        }} />
                    </div>
                </div>
            </div>

            {electionAnim && (
                <div style={{
                    background: "rgba(210,153,34,0.1)", border: "1px solid #d29922",
                    borderRadius: 8, padding: 12, marginBottom: 12,
                }}>
                    <div style={{ color: "#d29922", fontWeight: 600, fontSize: 13 }}>⚡ Election in progress...</div>
                </div>
            )}

            {recoveryMsg && (
                <div style={{
                    background: "rgba(35,134,54,0.1)", border: "1px solid #238636",
                    borderRadius: 8, padding: 12, marginBottom: 12,
                }}>
                    <div style={{ color: "#238636", fontWeight: 600, fontSize: 13 }}>✓ Mid-Round Recovery Complete</div>
                </div>
            )}
        </div>
    );
}
