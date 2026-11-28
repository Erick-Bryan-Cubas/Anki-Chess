export function isPortuguese() {
  return (window.ANKI_CHESS_LANGUAGE || document.documentElement.lang).toLowerCase().startsWith('pt');
}

export function uiText(en: string, pt: string) {
  return isPortuguese() ? pt : en;
}
