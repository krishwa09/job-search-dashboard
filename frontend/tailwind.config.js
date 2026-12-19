/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        surface: '#ffffff',
        plane: '#f9f9f9',
        ink: { DEFAULT: '#191919', muted: '#666666', faint: '#8c8c8c' },
        hair: '#e7e7e7',
        rule: '#c2c2c2',
        brand: {
          50: '#eef5fd', 100: '#cce3fd', 200: '#9dc8f7', 300: '#6aabf1',
          400: '#338ced', 500: '#257de0', 600: '#1b64be', 700: '#1757ac', 800: '#0f4a96',
        },
        state: {
          good: '#0aac23', warning: '#fbb315', serious: '#f18a59', critical: '#dc3c3d',
          goodInk: '#006c10',
        },
        accent: { orange: '#f47230', aqua: '#00b894', violet: '#6a4ce2', magenta: '#ee7fac' },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(11,11,11,0.04), 0 1px 3px rgba(11,11,11,0.06)',
        pop: '0 8px 24px rgba(11,11,11,0.12), 0 2px 6px rgba(11,11,11,0.08)',
      },
      borderRadius: { xl2: '14px' },
    },
  },
  plugins: [],
}
