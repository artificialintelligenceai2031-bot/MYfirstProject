export default {
  cacheDir: process.env.PIBZU_VITE_CACHE,
  server: {
    proxy: {
      '/api': {
        target: process.env.PIBZU_DEV_API || 'http://127.0.0.1:8100',
        changeOrigin: true,
      },
    },
  },
  preview: { port: 3000 },
}
