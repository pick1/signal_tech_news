import React from 'react'
import ReactDOM from 'react-dom/client'
import { AppContent } from './App'
import { ErrorBoundary } from './ErrorBoundary'
import './styles/index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ErrorBoundary>
      <AppContent />
    </ErrorBoundary>
  </React.StrictMode>
);