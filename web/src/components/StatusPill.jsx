const LABELS = {
  green: "Green",
  amber: "Amber",
  red: "Red",
};

export default function StatusPill({ level = "green", large = false }) {
  const safe = LABELS[level] ? level : "green";
  return (
    <span className={`status-pill status-${safe} ${large ? "status-large" : ""}`}>
      <span className="status-dot" aria-hidden="true" />
      {LABELS[safe]}
    </span>
  );
}
