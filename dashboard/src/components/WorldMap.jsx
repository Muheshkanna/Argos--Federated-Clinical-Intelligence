import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const STATUS_COLORS = {
    healthy: "#22c55e",
    drifting: "#f59e0b",
    critical: "#ef4444",
    failed: "#6b7280",
};

export default function WorldMap({ nodeStates, raftState }) {
    const mapRef = useRef(null);
    const mapInstance = useRef(null);
    const markersRef = useRef({});

    useEffect(() => {
        if (!mapRef.current) return;

        // Initialize map
        if (!mapInstance.current) {
            mapInstance.current = L.map(mapRef.current, {
                center: [20, 10],
                zoom: 2,
                zoomControl: false,
                attributionControl: false
            });

            L.tileLayer(
                "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
                { maxZoom: 16 }
            ).addTo(mapInstance.current);
            L.tileLayer(
                "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
                { maxZoom: 16 }
            ).addTo(mapInstance.current);
        }

        const nodes = Object.entries(nodeStates || {});

        // Update markers
        nodes.forEach(([nodeId, node]) => {
            if (!node || !node.location) return;

            const isLeader = node.is_leader || nodeId === raftState?.current_leader;
            const color = STATUS_COLORS[node.status] || "#22c55e";

            if (!markersRef.current[nodeId]) {
                markersRef.current[nodeId] = L.circleMarker(node.location, {
                    radius: isLeader ? 12 : 8,
                    color: isLeader ? "#d29922" : color,
                    fillColor: color,
                    fillOpacity: 0.8,
                    weight: isLeader ? 3 : 1
                }).addTo(mapInstance.current);
            } else {
                markersRef.current[nodeId].setLatLng(node.location);
                markersRef.current[nodeId].setStyle({
                    radius: isLeader ? 12 : 8,
                    color: isLeader ? "#d29922" : color,
                    fillColor: color
                });
            }
        });

        return () => {
            // No cleanup here to avoid flickering in dev mode, 
            // but in production you might want to destroy.
        };
    }, [nodeStates, raftState]);

    return (
        <div className="glass-card" style={{ padding: 0, overflow: 'hidden' }}>
            <div style={{ padding: "14px 20px", borderBottom: "1px solid rgba(255,255,255,0.1)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontWeight: 600, fontSize: 15 }}>Global Node Network</span>
                <span style={{ fontSize: 12, color: "#8b949e" }}>
                    Round: {raftState?.current_round || 0} | Term: {raftState?.current_term || 1}
                </span>
            </div>
            <div ref={mapRef} style={{ height: 380, width: "100%", background: "#0a0e14" }} />
        </div>
    );
}
