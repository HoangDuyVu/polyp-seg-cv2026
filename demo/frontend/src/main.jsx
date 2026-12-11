import React from 'react'
import ReactDOM from 'react-dom/client'
import '@fontsource/be-vietnam-pro/400.css'
import '@fontsource/be-vietnam-pro/600.css'
import '@fontsource/be-vietnam-pro/700.css'
import './index.css'
import App from './App.jsx'
import Site from './site/Site.jsx'
import { I18nProvider } from './i18n.js'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <I18nProvider>
      {import.meta.env.VITE_STATIC === '1' ? <Site /> : <App />}
    </I18nProvider>
  </React.StrictMode>,
)
