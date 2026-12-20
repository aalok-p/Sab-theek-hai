import { useEffect } from "react";
import { CheckCircle2, CircleAlert, CircleX, X } from "lucide-react";

export const inputClass =
  "min-h-[44px] w-full rounded-control border border-outline bg-surface px-md py-sm font-body text-body-md text-on-surface placeholder:text-muted transition-colors focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20";

export const primaryButtonClass =
  "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-control bg-primary px-lg py-2.5 font-label text-label-lg text-on-primary transition-opacity hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-50";

export const secondaryButtonClass =
  "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-control border border-outline bg-surface-card px-lg py-2.5 font-label text-label-lg text-on-surface-card transition-colors hover:bg-surface-subtle disabled:cursor-not-allowed disabled:opacity-50";

export const quietButtonClass =
  "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-control bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle";

export function Field({ label, hint, children, className = "" }) {
  return (
    <label className={`flex flex-col gap-xs ${className}`}>
      <span className="font-label text-label-md text-on-surface">{label}</span>
      {children}
      {hint ? <span className="font-label text-label-sm text-muted">{hint}</span> : null}
    </label>
  );
}

export function Card({ children, className = "" }) {
  return (
    <article className={`rounded-card border border-outline bg-surface-card p-lg shadow-soft ${className}`}>
      {children}
    </article>
  );
}

export function StatusBadge({ level = "green", label, className = "" }) {
  const tone =
    level === "red"
      ? "bg-red-container text-on-red-container"
      : level === "amber"
        ? "bg-amber-container text-on-amber-container"
        : "bg-primary-container text-on-primary-container";
  const Icon = level === "red" ? CircleX : level === "amber" ? CircleAlert : CheckCircle2;
  return (
    <span
      role="status"
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 font-label text-label-sm ${tone} ${className}`}
    >
      <Icon className="h-4 w-4" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}

export function Toast({ message, onClose }) {
  useEffect(() => {
    if (!message) return undefined;
    const timer = setTimeout(onClose, 3200);
    return () => clearTimeout(timer);
  }, [message, onClose]);

  if (!message) return null;
  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed inset-x-0 bottom-24 z-50 mx-auto flex w-[calc(100%-32px)] max-w-md animate-fade-up items-center gap-sm rounded-control border border-outline bg-on-surface px-lg py-md text-surface-card shadow-lg"
    >
      <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
      <span className="font-label text-label-md">{message}</span>
    </div>
  );
}

export function Modal({ open, title, onClose, children, footer }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center bg-on-surface/40 p-0 sm:items-center sm:p-lg" onMouseDown={onClose}>
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-title"
        className="max-h-[92vh] w-full max-w-md animate-fade-up overflow-y-auto rounded-t-card border border-outline bg-surface-card p-lg shadow-xl sm:rounded-card"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="mb-lg flex items-center justify-between gap-sm">
          <h2 id="modal-title" className="font-headline text-headline-md text-on-surface-card">
            {title}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="flex h-11 w-11 items-center justify-center rounded-control border border-outline bg-surface text-on-surface transition-colors hover:bg-surface-subtle"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
        {children}
        {footer ? <div className="mt-lg">{footer}</div> : null}
      </section>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, body, action }) {
  return (
    <div className="flex flex-col items-center gap-sm rounded-card border border-dashed border-outline bg-surface-card px-lg py-xl text-center">
      {Icon ? (
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-container text-on-primary-container">
          <Icon className="h-6 w-6" aria-hidden="true" />
        </div>
      ) : null}
      <h3 className="font-title text-title-md text-on-surface-card">{title}</h3>
      <p className="max-w-xs font-body text-body-md text-muted">{body}</p>
      {action}
    </div>
  );
}

export function SegmentedControl({ options, value, onChange, label }) {
  return (
    <div className="inline-flex w-full items-center gap-xs rounded-control bg-surface-subtle p-xs" role="group" aria-label={label}>
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={`min-h-[36px] flex-1 rounded-sm px-md py-xs font-label text-label-sm transition-colors ${
              active
                ? "bg-surface-card text-on-surface shadow-sm"
                : "text-muted hover:text-on-surface"
            }`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

export function SkeletonCard({ className = "" }) {
  return <div className={`skeleton animate-shimmer rounded-card border border-outline ${className}`} aria-hidden="true" />;
}
