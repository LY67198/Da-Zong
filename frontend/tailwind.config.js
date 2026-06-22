/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js}'],
  theme: {
    extend: {
      colors: {
        accent: '#7ba5c4',
        'accent-hover': '#6493b5',
        'accent-link': '#5a8bb5',
        'risk-high': '#c97a6e',
        'risk-medium': '#c9a96e',
        'risk-low': '#7a9e7e',
        'text-primary': '#1d1d1f',
        'text-secondary': '#6e6e73',
        'text-placeholder': '#aeaeb2',
        'border-light': '#d2d2d7',
        'page-bg': '#f5f5f7',
        'sidebar-bg': '#fafafa',
      },
      borderRadius: {
        btn: '12px',
        card: '16px',
        input: '10px',
        modal: '20px',
      },
    },
  },
}
