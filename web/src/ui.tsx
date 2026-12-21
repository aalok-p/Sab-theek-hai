import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react';

export function Page({ children, narrow = false, center = false }: { children: ReactNode; narrow?: boolean; center?: boolean }) {
  const classes = ['page'];
  if (center) classes.push('page-center');
  return (
    <main className={classes.join(' ')}>
      <div className={`shell ${narrow ? 'shell-narrow' : ''} stack`}>{children}</div>
    </main>
  );
}

export function Card({ children, tone }: { children: ReactNode; tone?: 'red' | 'amber' | 'green' }) {
  return <section className={`card ${tone ? `card-${tone}` : ''} stack`}>{children}</section>;
}

export function Button({
  variant = 'primary',
  block,
  small,
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'danger'; block?: boolean; small?: boolean }) {
  const classes = ['btn', `btn-${variant}`];
  if (block) classes.push('btn-block');
  if (small) classes.push('btn-small');
  if (className) classes.push(className);
  return <button {...props} className={classes.join(' ')} />;
}

export function Field({ label, ...props }: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="field">
      <span className="label">{label}</span>
      <input className="input" {...props} />
    </label>
  );
}

export function Chip({ label, selected, onClick }: { label: string; selected?: boolean; onClick: () => void }) {
  return (
    <button type="button" className={`chip ${selected ? 'chip-selected' : ''}`} onClick={onClick}>
      {label}
    </button>
  );
}

export function Avatar({ label, size = 44 }: { label?: string; size?: number }) {
  return (
    <div className="avatar" style={{ width: size, height: size, fontSize: size * 0.38 }}>
      {initials(label)}
    </div>
  );
}

export function ErrorText({ message }: { message?: string }) {
  if (!message) return null;
  return <p className="error">{message}</p>;
}

export function Badge({ level }: { level?: string }) {
  const value = level || 'green';
  const tone = value === 'red' ? 'red' : value === 'amber' ? 'amber' : 'green';
  return <span className={`badge badge-${tone}`}>{value.toUpperCase()}</span>;
}

export function Spinner({ label = 'Loading...' }: { label?: string }) {
  return <p className="spinner">{label}</p>;
}

export function initials(value?: string) {
  const parts = String(value || '')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 1).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export const languages = [
  { label: 'Hindi / Hinglish', code: 'hi-IN' },
  { label: 'English', code: 'en-IN' },
  { label: 'Kannada', code: 'kn-IN' },
];

export function formatDate(value?: string) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'short' });
}

export function levelTone(level?: string): 'red' | 'amber' | 'green' | undefined {
  if (level === 'red') return 'red';
  if (level === 'amber') return 'amber';
  if (level === 'green') return 'green';
  return undefined;
}

export function medLabel(value?: string) {
  if (value === 'yes') return 'Taken on time';
  if (value === 'partial') return 'Partly taken';
  if (value === 'no') return 'Not taken';
  return 'Not mentioned';
}

export function moodLabel(value?: string) {
  const labels: Record<string, string> = {
    good: 'Good',
    neutral: 'Neutral',
    low: 'Low',
    anxious: 'Anxious',
    irritable: 'Irritable',
  };
  return labels[String(value || '')] || 'Not clear';
}
