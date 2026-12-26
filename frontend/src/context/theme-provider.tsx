import React, { createContext, useContext, useEffect, useState } from 'react'

export type ThemeMode = 'dark' | 'light'
export type AccentSkin = 'cobalt' | 'emerald' | 'copper' | 'carbon'

interface ThemeContextValue {
  theme: ThemeMode
  setTheme: (t: ThemeMode) => void
  accent: AccentSkin
  setAccent: (a: AccentSkin) => void
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: 'dark',
  setTheme: () => {},
  accent: 'cobalt',
  setAccent: () => {},
})

export function ThemeProvider({
  children,
  storageKey = 'open_hx_theme_v2',
  defaultTheme = 'dark',
}: {
  children: React.ReactNode
  storageKey?: string
  defaultTheme?: ThemeMode
}) {
  const [theme, setThemeState] = useState<ThemeMode>(() => {
    try {
      const q = new URLSearchParams(window.location.search).get('theme')
      if (q === 'light' || q === 'dark') return q
      const saved = localStorage.getItem(storageKey)
      if (saved === 'light' || saved === 'dark') return saved
    } catch {
      /* ignore */
    }
    return defaultTheme
  })

  const [accent, setAccentState] = useState<AccentSkin>(() => {
    try {
      const saved = localStorage.getItem(`${storageKey}_accent`) as AccentSkin | null
      if (saved && ['cobalt', 'emerald', 'copper', 'carbon'].includes(saved)) return saved
    } catch {
      /* ignore */
    }
    return 'cobalt'
  })

  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', theme === 'dark')
    root.dataset.theme = theme
    root.dataset.accent = accent
    try {
      localStorage.setItem(storageKey, theme)
      localStorage.setItem(`${storageKey}_accent`, accent)
    } catch {
      /* ignore */
    }
  }, [theme, accent, storageKey])

  // Expose native desktop menu hook
  useEffect(() => {
    ;(window as unknown as Record<string, unknown>).setTheme = (t: string) =>
      setThemeState(t === 'light' ? 'light' : 'dark')
  }, [])

  return (
    <ThemeContext.Provider
      value={{
        theme,
        setTheme: setThemeState,
        accent,
        setAccent: setAccentState,
      }}
    >
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  return useContext(ThemeContext)
}
