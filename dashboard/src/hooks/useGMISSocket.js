import { useState, useEffect, useRef, useCallback } from "react";

const WS_URL = "ws://localhost:8000/ws";

export function useGMISSocket() {
    const [nodeStates, setNodeStates] = useState({});
    const [raftState, setRaftState] = useState({ current_round: 0, gradients_collected: 0, total_nodes: 5, current_leader: null, current_term: 1, election_in_progress: false });
    const [trainingHistory, setTrainingHistory] = useState([]);
    const [driftAlerts, setDriftAlerts] = useState([]);
    const [raftEvents, setRaftEvents] = useState([]);
    const [trainingStatus, setTrainingStatus] = useState({ status: "IDLE", message: "" });
    const [diagnosticCase, setDiagnosticCase] = useState(null);
    const [connected, setConnected] = useState(false);
    const wsRef = useRef(null);

    const connect = useCallback(() => {
        const ws = new WebSocket(WS_URL);
        wsRef.current = ws;

        ws.onopen = () => {
            setConnected(true);
            console.log("[WS] Connected to GMIS backend");
            // Keep-alive ping every 25s
            const pingInterval = setInterval(() => ws.readyState === 1 && ws.send("ping"), 25000);
            ws.pingInterval = pingInterval;
        };

        ws.onmessage = (event) => {
            const msg = JSON.parse(event.data);
            if (msg === "pong") return;

            const { type, data } = msg;

            switch (type) {
                case "FULL_STATE":
                    setNodeStates(data.node_states);
                    setRaftState(prev => ({ ...prev, ...data.raft_state }));
                    setTrainingHistory(data.training_history);
                    setDriftAlerts(data.drift_alerts);
                    break;

                case "DRIFT_ALERT":
                    setDriftAlerts(prev => [data, ...prev].slice(0, 20));
                    setNodeStates(prev => ({
                        ...prev,
                        [data.node_id]: {
                            ...prev[data.node_id],
                            drift_score: data.drift_score,
                            status: data.severity === "CRITICAL" ? "critical" : "drifting",
                        }
                    }));
                    break;

                case "TRAINING_ROUND_COMPLETE":
                    setTrainingHistory(prev => [...prev, data].slice(-50));
                    setRaftState(prev => ({ ...prev, current_round: data.round_id, gradients_collected: 0 }));
                    break;

                case "RAFT_EVENT":
                    setRaftEvents(prev => [data, ...prev].slice(0, 50));
                    if (data.event_type === "leader_failure") {
                        setNodeStates(prev => ({
                            ...prev,
                            [data.node_id]: { ...prev[data.node_id], status: "failed", is_leader: false }
                        }));
                        setRaftState(prev => ({ ...prev, election_in_progress: true }));
                    }
                    if (data.event_type === "election_complete") {
                        setRaftState(prev => ({ ...prev, current_leader: data.new_leader, current_term: data.term, election_in_progress: false }));
                        setNodeStates(prev => {
                            const updated = { ...prev };
                            Object.keys(updated).forEach(id => { updated[id] = { ...updated[id], is_leader: id === data.new_leader }; });
                            return updated;
                        });
                    }
                    break;

                case "GRADIENT_UPDATE":
                    setRaftState(prev => ({ ...prev, gradients_collected: data.gradients_collected }));
                    break;
                
                case "SESSION_STATUS":
                    setTrainingStatus(data);
                    break;
                
                case "DIAGNOSTIC_CASE":
                    setDiagnosticCase(data);
                    break;

                default: break;
            }
        };

        ws.onclose = () => {
            setConnected(false);
            if (ws.pingInterval) clearInterval(ws.pingInterval);
            // Auto-reconnect after 3 seconds
            setTimeout(connect, 3000);
        };
    }, []);

    useEffect(() => { connect(); return () => wsRef.current?.close(); }, [connect]);

    return { nodeStates, raftState, trainingHistory, driftAlerts, raftEvents, trainingStatus, diagnosticCase, connected };
}
