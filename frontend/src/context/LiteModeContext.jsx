import { createContext, useContext, useEffect, useState } from "react";

/**
 * Lite Mode (Part N.6) — disables 3D visuals and heavy animation in favor of
 * static equivalents, for low-end devices or metered data.
 *
 * Stored in localStorage so the preference persists. Defaults to false.
 * The Weather Globe and cinematic animations check this before rendering.
 */
const LiteModeContext = createContext({ lite: false, setLite: () => {} });
const STORAGE_KEY = "croptech.lite_mode";

export function LiteModeProvider({ children }) {
  const [lite, setLiteState] = useState(() => {
    return localStorage.getItem(STORAGE_KEY) === "true";
  });

  const setLite = (value) => {
    setLiteState(value);
    localStorage.setItem(STORAGE_KEY, String(value));
  };

  useEffect(() => {
    document.body.classList.toggle("lite-mode", lite);
  }, [lite]);

  return (
    <LiteModeContext.Provider value={{ lite, setLite }}>
      {children}
    </LiteModeContext.Provider>
  );
}

export function useLiteMode() {
  return useContext(LiteModeContext);
}
