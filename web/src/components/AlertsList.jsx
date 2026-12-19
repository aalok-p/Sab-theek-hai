function formatTime(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  return date.toLocaleString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

export default function AlertsList({ alerts = [] }) {
  return (
    <section className="section" aria-labelledby="alerts-title">
      <div className="section-head">
        <h2 id="alerts-title">Recent alerts</h2>
      </div>
      {alerts.length === 0 ? (
        <div className="card">
          <p className="muted">No alerts. That is good news.</p>
        </div>
      ) : (
        <ul className="alerts-list">
          {alerts.map((alert, index) => (
            <li key={`${alert.ts || "alert"}-${index}`} className={`card alert-card alert-${alert.level || "red"}`}>
              <div className="alert-head">
                <span className={`alert-level level-${alert.level || "red"}`}>
                  {(alert.level || "red").toUpperCase()}
                </span>
                <span className="muted small">{formatTime(alert.ts)}</span>
              </div>
              <p className="alert-text">{alert.text}</p>
              <p className="small ack-line">
                {alert.acked_by || alert.acked_at
                  ? `Acknowledged${alert.acked_at ? ` at ${formatTime(alert.acked_at)}` : ""}`
                  : "Not yet acknowledged"}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
