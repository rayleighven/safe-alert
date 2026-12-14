/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{vue,js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        // Civic Signal type stack. The resident interface opts out with
        // `.sa-resident-theme` (see src/styles/tokens.css).
        sans: ['"Public Sans"', 'Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', 'sans-serif'],
      },
      colors: {
        // Semantic tokens — values live in src/styles/tokens.css.
        paper: 'var(--sa-paper)',
        canvas: 'var(--sa-canvas-resident)',
        surface: 'var(--sa-surface)',
        sunken: 'var(--sa-sunken)',
        ink: {
          DEFAULT: 'var(--sa-ink)',
          secondary: 'var(--sa-ink-secondary)',
          muted: 'var(--sa-ink-muted)',
          faint: 'var(--sa-ink-faint)',
          inverse: 'var(--sa-ink-inverse)',
          'inverse-muted': 'var(--sa-ink-inverse-muted)',
          'inverse-faint': 'var(--sa-ink-inverse-faint)',
        },
        line: {
          DEFAULT: 'var(--sa-line)',
          strong: 'var(--sa-line-strong)',
          inverse: 'var(--sa-line-inverse)',
        },
        navy: {
          DEFAULT: 'var(--sa-navy)',
          strong: 'var(--sa-navy-strong)',
          soft: 'var(--sa-navy-soft)',
          line: 'var(--sa-navy-line)',
          chrome: 'var(--sa-chrome)',
        },
        ochre: {
          DEFAULT: 'var(--sa-ochre)',
          strong: 'var(--sa-ochre-strong)',
          soft: 'var(--sa-ochre-soft)',
          line: 'var(--sa-ochre-line)',
        },
        ok: {
          DEFAULT: 'var(--sa-ok)',
          soft: 'var(--sa-ok-soft)',
          line: 'var(--sa-ok-line)',
        },
        danger: {
          DEFAULT: 'var(--sa-danger)',
          soft: 'var(--sa-danger-soft)',
          line: 'var(--sa-danger-line)',
        },
        info: {
          DEFAULT: 'var(--sa-info)',
          soft: 'var(--sa-info-soft)',
          line: 'var(--sa-info-line)',
        },
        // Legacy brand ramp, retained so existing utility classes keep working.
        brand: {
          50: '#f0f6ff',
          100: '#e0edfe',
          200: '#bae0fd',
          300: '#7cc5fb',
          400: '#38a5f6',
          500: '#0e87ea',
          600: '#0269cd',
          700: '#0354a6',
          800: '#074788',
          900: '#0d2f57',
          950: '#081e3a',
        },
      },
      minHeight: {
        tap: 'var(--sa-tap)',
      },
      minWidth: {
        tap: 'var(--sa-tap)',
      },
      maxWidth: {
        content: 'var(--sa-content-max)',
      },
      boxShadow: {
        'card': 'var(--sa-shadow-1)',
        'card-hover': 'var(--sa-shadow-2)',
      },
    },
  },
  plugins: [],
}
