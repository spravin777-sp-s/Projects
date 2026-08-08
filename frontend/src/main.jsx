import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./context/AuthContext.jsx";
import { LiteModeProvider } from "./context/LiteModeContext.jsx";
import { startOfflineSync } from "./utils/offlineQueue.js";
import api from "./api/client.js";
import "./styles/global.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <LiteModeProvider>
          <App />
        </LiteModeProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>
);

// Start offline sync — flushes queued actions when connectivity returns (Part N.6)
startOfflineSync(api);
