/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        background: '#0B0D14',
        deepest: '#07080D',
        card: {
          DEFAULT: '#11141C',
          subtle: '#0D1018',
          hover: '#1A1E28',
        },
        border: {
          subtle: 'rgba(238, 240, 245, 0.08)',
          DEFAULT: 'rgba(238, 240, 245, 0.12)',
          active: 'rgba(238, 240, 245, 0.22)',
        },
        ink: {
          primary: '#EEF0F5',
          secondary: '#A3A9B8',
          muted: '#7A8296',
        },
        maritime: {
          50: '#F0F9FF',
          100: '#E0F2FE',
          200: '#BAE6FD',
          300: '#7DD3FC',
          400: '#38BDF8',
          500: '#0EA5E9',
          600: '#0284C7',
          700: '#0369A1',
          800: '#075985',
          900: '#0C4A6E',
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
      },
      boxShadow: {
        'card': 'inset 0 1px 0 rgba(238, 240, 245, 0.06)',
        'elevated': 'inset 0 1px 0 rgba(238, 240, 245, 0.08), 0 8px 24px rgba(0, 0, 0, 0.35)',
      }
    },
  },
  plugins: [],
}
