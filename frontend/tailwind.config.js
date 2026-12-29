/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#0C1020',
          900: '#101528',
          800: '#182038',
          700: '#25304F',
        },
        brand: {
          50: '#F4F0FF',
          100: '#EAE2FE',
          200: '#D4C5FD',
          400: '#9B7BF8',
          500: '#7C53F6',
          600: '#6D3BF0',
          700: '#5A2BD6',
        },
        canvas: '#F6F7FB',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        card: '0 2px 10px rgba(15, 23, 42, 0.035), 0 1px 2px rgba(15, 23, 42, 0.025)',
        soft: '0 8px 24px rgba(109, 59, 240, 0.12)',
      },
    },
  },
  plugins: [],
};
