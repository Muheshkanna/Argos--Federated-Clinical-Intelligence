export default function DriftAlertBanner({ alert }) {
    if (!alert) return null;
    return (
        <div style={{
            background: "rgba(248,81,73,0.08)",
            borderBottom: "1px solid #f85149",
            padding: "10px 24px",
            display: "flex", alignItems: "center", justifyContent: "space-between",
        }}>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                <div style={{
                    width: 8, height: 8, borderRadius: "50%", background: "#f85149",
                    boxShadow: "0 0 8px #f85149", animation: "pulse 1.5s infinite"
                }} />
                <span style={{ color: "#fca5a5", fontWeight: 600, fontSize: 13 }}>{alert.message}</span>
            </div>
            <span style={{ background: "#f85149", color: "white", padding: "2px 10px", borderRadius: 4, fontSize: 11, fontWeight: 700 }}>
                {alert.severity}
            </span>
        </div>
    );
}
