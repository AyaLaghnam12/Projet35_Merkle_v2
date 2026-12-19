import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import '@fontsource-variable/manrope'
import '@fontsource/ibm-plex-mono/400.css'
import '@fontsource/ibm-plex-mono/500.css'
import '@fontsource/ibm-plex-mono/600.css'
import './styles.css'
import App from './App.jsx'
import { ToastProvider } from './contexte/Toast.jsx'
import { RegistreProvider } from './contexte/Registre.jsx'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <ToastProvider>
        <RegistreProvider>
          <App />
        </RegistreProvider>
      </ToastProvider>
    </BrowserRouter>
  </React.StrictMode>,
)
