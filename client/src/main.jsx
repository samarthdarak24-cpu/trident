import React from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App.jsx';
import { AuthProvider } from './context/AuthContext';
import { LiveProvider } from './context/LiveContext';
import './index.css';
createRoot(document.getElementById('root')).render(<React.StrictMode><BrowserRouter><AuthProvider><LiveProvider><App /></LiveProvider></AuthProvider></BrowserRouter></React.StrictMode>);
