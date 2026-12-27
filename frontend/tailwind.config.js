/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: { extend: { colors: { sentinel: { bg: '#0d1117', panel: '#161b22', border: '#2a313c', text: '#e6edf3', muted: '#8b949e', accent: '#38bdf8' } } } },
  plugins: [],
};
