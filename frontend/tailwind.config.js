/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#08112B',
          900: '#0B1739',
          800: '#13234E',
          700: '#1C3268',
        },
        brand: {
          purple: '#6D28D9',
          indigo: '#4F46E5',
          blue: '#2563EB',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Segoe UI', 'system-ui', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
