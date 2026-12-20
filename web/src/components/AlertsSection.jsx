import { useState } from "react";
import { Bell, Check, Phone } from "lucide-react";
import { timeLabel } from "../lib/family.js";
import { EmptyState } from "./ui.jsx";

function when(iso) {
  if (!iso) return "Time not recorded";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  const day = date.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
  return `${day} · ${timeLabel(iso)}`;
}

export default function AlertsSection({ alerts = [], familyName = "Divyanshi", ackMap = {}, onAck }) {
  const [pendingKey, setPendingKey] = useState("");
  const acknowledge = async (alert, key) => {
    if (!onAck || pendingKey) return;
    setPendingKey(key);
    try {
      await onAck(alert, key);
    } finally {
      setPendingKey("");
    }
  };
  const ordered = [...alerts].sort((a, b) => {
    const aAcked = Boolean(a.acked_at || ackMap[a.sk || a.ts]);
    const bAcked = Boolean(b.acked_at || ackMap[b.sk || b.ts]);
    if (aAcked !== bAcked) return aAcked ? 1 : -1;
    return String(b.ts || "").localeCompare(String(a.ts || ""));
  });

  return (
    <section aria-labelledby="alerts-title" className="flex flex-col gap-sm">
      <div className="flex items-center justify-between gap-sm">
        <h2 id="alerts-title" className="font-title text-title-md text-on-surface">
          Recent alerts
        </h2>
        {alerts.length ? (
          <span className="font-label text-label-sm text-muted">
            {ordered.filter((alert) => !(alert.acked_at || ackMap[alert.sk || alert.ts])).length} waiting
          </span>
        ) : null}
      </div>

      {alerts.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="No alerts yet"
          body="If a red-flag symptom is mentioned, it will appear here right away."
        />
      ) : (
        <ul className="flex flex-col gap-sm">
          {ordered.map((alert, index) => {
            const key = alert.sk || `${alert.ts || "alert"}-${index}`;
            const level = alert.level || "red";
            const local = ackMap[key] || ackMap[alert.sk || alert.ts];
            const ackedAt = alert.acked_at || local?.at;
            const ackedBy = alert.acked_by || local?.by;
            const acknowledged = Boolean(ackedAt || ackedBy);
            const isRed = level === "red";

            return (
              <li
                key={key}
                className={`rounded-card border bg-surface-card p-lg shadow-soft ${
                  isRed
                    ? acknowledged
                      ? "border-outline border-l-4 border-l-red/50"
                      : "border-red-container border-l-4 border-l-red"
                    : "border-outline border-l-4 border-l-amber"
                }`}
              >
                <div className="mb-sm flex items-center justify-between gap-sm">
                  <span
                    className={`rounded-md px-2 py-0.5 font-label text-label-sm uppercase tracking-wide ${
                      isRed ? "bg-red-container text-on-red-container" : "bg-amber-container text-on-amber-container"
                    }`}
                  >
                    {level}
                  </span>
                  <span className="font-label text-label-sm text-muted">{when(alert.ts)}</span>
                </div>

                <p className="mb-sm font-body text-body-md text-on-surface-card">{alert.text}</p>

                {acknowledged ? (
                  <div className="flex items-start gap-sm rounded-control bg-primary-container p-sm text-on-primary-container">
                    <Check className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <span className="font-label text-label-sm">
                      Acknowledged by {ackedBy || familyName}
                      {ackedAt ? ` at ${timeLabel(ackedAt)}` : ""}.
                    </span>
                  </div>
                ) : (
                  <div className="flex flex-wrap items-center gap-sm">
                    <button
                      type="button"
                      onClick={() => acknowledge(alert, key)}
                      disabled={pendingKey === key}
                      className="inline-flex min-h-[44px] items-center gap-2 rounded-control bg-primary px-md py-2 font-label text-label-md text-on-primary transition-opacity hover:opacity-95 disabled:opacity-60"
                    >
                      <Check className="h-4 w-4" aria-hidden="true" />
                      {pendingKey === key ? "Acknowledging…" : "Got it"}
                    </button>
                    <a
                      href="tel:112"
                      className="inline-flex min-h-[44px] items-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
                    >
                      <Phone className="h-4 w-4" aria-hidden="true" />
                      Emergency: 112
                    </a>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
