/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        'warm-white': '#FAFAF7',
        'warm-ivory': '#FAFAF7',
        'deep-teal': '#155E63',
        'deep-teal-hover': '#10494D',
        'dark-forest': '#174C49',
        'dark-forest-deep': '#103936',
        emerald: '#3D8B78',
        'soft-emerald': '#3D8B78',
        'light-mint': '#E7F3EF',
        'soft-mint': '#E7F3EF',
        charcoal: '#253238',
        'muted-grey': '#526065',
        'subtle-grey': '#899497',
        'soft-cream': '#F4F0E8',
        cream: '#F4F0E8',
        'warm-border': '#E4DFD4',
        'mint-border': '#C8DFD6',
      },
      fontFamily: {
        sans: ['Manrope', 'Inter', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['"DM Sans"', 'Manrope', 'Inter', 'system-ui', 'sans-serif'],
        label: ['Inter', 'Manrope', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(23, 76, 73, 0.04), 0 8px 24px rgba(37, 50, 56, 0.045)',
        elevated: '0 4px 12px rgba(23, 76, 73, 0.07), 0 18px 40px rgba(37, 50, 56, 0.09)',
        hero: '0 12px 32px rgba(21, 94, 99, 0.16), 0 2px 6px rgba(23, 76, 73, 0.08)',
        panel: 'inset 0 1px 0 rgba(255, 255, 255, 0.65), 0 2px 10px rgba(37, 50, 56, 0.04)',
      },
      borderRadius: {
        card: '18px',
        hero: '24px',
      },
    },
  },
  plugins: [],
};
