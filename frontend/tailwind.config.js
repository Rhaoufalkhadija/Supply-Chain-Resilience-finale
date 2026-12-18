export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      colors: {
        sc: {
          bg: '#0B1220',
          sidebar: '#111C2E',
          card: '#172438',
          cardHover: '#1D2D46',
          border: '#233554',
          blue: '#318CE7',
          teal: '#20B8A5',
          green: '#16A36A',
          orange: '#E5A33D',
          red: '#E05252',
          text: '#F1F5F9',
          muted: '#94A3B8',
        },
      },
      boxShadow: {
        card: '0 4px 20px -2px rgba(2, 6, 23, 0.45)',
      },
    },
  },
  plugins: [],
}
