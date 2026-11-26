import { useCallback, useEffect, useState } from "react";

function applyTheme(mode) {
  const root = document.documentElement;
  if (mode === "system") {
    root.removeAttribute("data-theme");
  } else {
    root.setAttribute("data-theme", mode);
  }
}

export function useTheme() {
  const [mode, setMode] = useState(() => {
    try {
      return localStorage.getItem("jr_theme") || "system";
    } catch {
      return "system";
    }
  });

  useEffect(() => {
    applyTheme(mode);
    try {
      localStorage.setItem("jr_theme", mode);
    } catch {
      /* ignore */
    }
  }, [mode]);

  const cycle = useCallback(() => {
    setMode((prev) => (prev === "light" ? "dark" : prev === "dark" ? "system" : "light"));
  }, []);

  return { mode, setMode, cycle };
}
