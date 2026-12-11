import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev: Vite (5173) proxy /api về FastAPI (8000). Build: FastAPI phục vụ dist/.
// Bản tĩnh (`npm run build:static`, mode "static"): đọc kết quả xuất sẵn trong static-public/data,
// đường dẫn tương đối (base './') để đặt được ở bất kỳ đâu, ví dụ GitHub Pages; ra thư mục demo/site.
export default defineConfig(({ mode }) => {
  const isStatic = mode === 'static'
  return {
    plugins: [
      react(),
      isStatic && {
        name: 'static-title',
        transformIndexHtml: (html) => html.replace('<html lang="vi">', '<html lang="en">').replace(/<title>.*<\/title>/,
          '<title>Closing the Gap from PraNet to Polyp-PVT</title>\n    ' +
          '<meta name="description" content="Project page of a controlled study of coarse-to-fine polyp segmentation: ' +
          'encoder, coarse head, training recipe and reverse attention, with interactive results from the real checkpoints." />'),
      },
    ],
    define: { __DATA_VERSION__: JSON.stringify(Date.now().toString(36)) },
    base: isStatic ? './' : '/',
    publicDir: isStatic ? 'static-public' : 'public',
    build: isStatic ? { outDir: '../site', emptyOutDir: true } : {},
    server: {
      port: 5173,
      proxy: { '/api': 'http://127.0.0.1:8000' },
    },
  }
})
