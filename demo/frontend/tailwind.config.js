/** Token màu, chữ, hình khối theo demo/design.md mục 4. */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        page: '#E9EDF3',
        card: '#FFFFFF',
        ink: { DEFAULT: '#1B2130', soft: '#5C6578', mute: '#98A1B2' },
        line: '#E6EAF1',
        primary: { DEFAULT: '#2B5CE6', soft: '#EAF0FE' },
        indigo: '#6C6FF2',
        mint: '#2FCB9B',
        amber: '#F5A524',
        danger: '#E5484D',
      },
      fontFamily: {
        sans: ['"Be Vietnam Pro"', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 10px 30px rgba(27,39,94,0.07)',
      },
    },
  },
  plugins: [],
}
