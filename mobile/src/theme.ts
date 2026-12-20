export const colors = {
  background: '#F7F2E8',
  surface: '#FFFDF9',
  card: '#FFFFFF',
  ink: '#1B2621',
  inkSoft: '#3F4F47',
  muted: '#7A8881',
  border: '#E8DFD1',
  teal: '#156B5B',
  tealDark: '#0C4A3F',
  tealSoft: '#E1F2ED',
  amber: '#B45A0B',
  amberSoft: '#FDF0D8',
  red: '#B42318',
  redSoft: '#FDECEA',
  green: '#18794E',
  greenSoft: '#E5F4EB',
  white: '#FFFFFF',
};

export function levelColor(level?: string) {
  if (level === 'red') return colors.red;
  if (level === 'amber') return colors.amber;
  return colors.green;
}

export function levelBackground(level?: string) {
  if (level === 'red') return colors.redSoft;
  if (level === 'amber') return colors.amberSoft;
  return colors.greenSoft;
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
