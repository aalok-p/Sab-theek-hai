export const colors = {
  background: '#f7f4ee',
  card: '#ffffff',
  ink: '#1f2933',
  muted: '#5f6b7a',
  border: '#ddd5c7',
  teal: '#0f766e',
  tealSoft: '#d9f2ef',
  amber: '#b45309',
  amberSoft: '#fef3c7',
  red: '#b91c1c',
  redSoft: '#fee2e2',
  green: '#15803d',
  greenSoft: '#dcfce7',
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

export const languages = [
  { label: 'Hindi / Hinglish', code: 'hi-IN' },
  { label: 'English', code: 'en-IN' },
  { label: 'Kannada', code: 'kn-IN' },
];
