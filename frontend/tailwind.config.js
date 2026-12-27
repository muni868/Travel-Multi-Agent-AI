/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        heading: ['"DM Serif Display"', 'Georgia', 'serif'],
        body: ['"Plus Jakarta Sans"', 'system-ui', 'sans-serif'],
        sans: ['"Plus Jakarta Sans"', 'system-ui', 'sans-serif'],
      },
      colors: {
        // Primary: Warm Terracotta / Coral
        terracotta: {
          50:  '#FDF6F0',
          100: '#FBE8DF',
          200: '#F5C8B8',
          300: '#EEA28C',
          400: '#E77E63',
          500: '#E2725B', // Primary Accent
          600: '#D95338', // Hover / Main CTA
          700: '#B83A22',
          800: '#942B17',
          900: '#752110',
        },
        // Secondary: Deep Forest Teal
        teal: {
          50:  '#F2F7F6',
          100: '#E0EDE9',
          200: '#BFD9D2',
          300: '#95C0B6',
          400: '#64A194',
          500: '#2A6F63',
          600: '#1B4B43', // Secondary Dark / Accent
          700: '#12352F',
          800: '#0C2420',
          900: '#061412',
        },
        // Warm Off-White Surfaces & Neutral Tones
        warm: {
          bg:     '#FAF7F2', // Page background
          card:   '#FFFFFF', // Elevated card surface
          inner:  '#F5F0E8', // Nested inner container
          border: '#EADFD2', // Subdued warm border
          muted:  '#7A7067', // Subdued text
          dark:   '#2C2723', // Dark text / headings
        }
      },
      boxShadow: {
        'warm-sm': '0 1px 3px rgba(44, 39, 35, 0.05), 0 1px 2px rgba(44, 39, 35, 0.03)',
        'warm-md': '0 4px 12px rgba(44, 39, 35, 0.07), 0 2px 4px rgba(44, 39, 35, 0.03)',
        'warm-lg': '0 12px 24px rgba(44, 39, 35, 0.09), 0 4px 8px rgba(44, 39, 35, 0.04)',
      },
      animation: {
        'fade-in':    'fadeIn 0.4s cubic-bezier(0.16, 1, 0.3, 1)',
        'slide-up':   'slideUp 0.4s cubic-bezier(0.16, 1, 0.3, 1)',
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      },
      keyframes: {
        fadeIn:  { from: { opacity: 0 }, transform: 'scale(0.99)', to: { opacity: 1 }, transform: 'scale(1)' },
        slideUp: { from: { opacity: 0, transform: 'translateY(16px)' }, to: { opacity: 1, transform: 'translateY(0)' } },
      }
    },
  },
  plugins: [],
}
