import type { UserConfigOpts } from '$Types/UserConfig';
import { BOARD_THEMES } from '$utils/themeData';
import { uiText } from '$utils/configs/language';
import { forkCommand, type SaveResult } from '$anki/forkBridge';

export type BoardPalette = { light: string; dark: string };
const customKey = 'ankichess:board-themes';
const colorPattern = /^#[0-9a-f]{6}$/i;
type BoardOptions = Pick<UserConfigOpts, 'boardTheme' | 'boardLight' | 'boardDark'>;

function validPalette(value: unknown): value is BoardPalette {
  if (!value || typeof value !== 'object' || !('light' in value) || !('dark' in value)) return false;
  const { light, dark } = value;
  return typeof light === 'string' && typeof dark === 'string' &&
    colorPattern.test(light) && colorPattern.test(dark) && light.toLowerCase() !== dark.toLowerCase();
}

function validName(name: string) {
  return !!name && [...name].length <= 32 && !/[\x00-\x1f\x7f]/.test(name) && !Object.hasOwn(Object.prototype, name);
}

function readLibrary() {
  try {
    const source = window.ANKI_CHESS_BOARD_THEMES ?? JSON.parse(localStorage.getItem(customKey) ?? '{}');
    if (!source || typeof source !== 'object') return {};
    return Object.fromEntries(Object.entries(source).filter(([name, palette]) =>
      validName(name) && !Object.hasOwn(BOARD_THEMES, name) && validPalette(palette))) as Record<string, BoardPalette>;
  } catch {
    return {};
  }
}

export const boardThemes = $state({ custom: readLibrary(), editorOpen: false });

function embeddedPalette(config: BoardOptions) {
  const palette = { light: config.boardLight, dark: config.boardDark };
  return validPalette(palette) ? palette : undefined;
}

export function availableBoardThemes(config: BoardOptions) {
  const themes = { ...BOARD_THEMES, ...boardThemes.custom };
  const saved = embeddedPalette(config);
  if (saved && validName(config.boardTheme) && !Object.hasOwn(BOARD_THEMES, config.boardTheme)) {
    themes[config.boardTheme] = saved;
  }
  return themes;
}

export function boardPalette(config: BoardOptions): BoardPalette {
  const available = availableBoardThemes(config);
  return Object.hasOwn(available, config.boardTheme) ? available[config.boardTheme] : BOARD_THEMES.wood;
}

export function selectBoardTheme(config: BoardOptions, name: string) {
  const themes = availableBoardThemes(config);
  if (!Object.hasOwn(themes, name)) return;
  const custom = !Object.hasOwn(BOARD_THEMES, name);
  config.boardTheme = name;
  config.boardLight = custom ? themes[name].light : '';
  config.boardDark = custom ? themes[name].dark : '';
}

export async function addBoardTheme(name: string, palette: BoardPalette, config: BoardOptions) {
  if (!validName(name)) return uiText('Enter a name of up to 32 characters.', 'Informe um nome de até 32 caracteres.');
  if (Object.keys(availableBoardThemes(config)).some((key) => key.toLowerCase() === name.toLowerCase())) {
    return uiText('A theme with this name already exists.', 'Já existe um tema com esse nome.');
  }
  if (!validPalette(palette)) return uiText('Choose two different square colors.', 'Escolha duas cores diferentes para as casas.');

  const saved = { ...boardThemes.custom, [name]: palette };
  if (window.ANKI_CHESS_BOARD_THEMES !== undefined) {
    const result = await forkCommand<SaveResult>('saveBoardTheme', { name, ...palette });
    if (!result || result.error) return result?.error ?? uiText('Could not save the theme.', 'Não foi possível salvar o tema.');
  } else {
    try {
      localStorage.setItem(customKey, JSON.stringify(saved));
    } catch {
      return uiText('This device could not store the theme.', 'Não foi possível guardar o tema neste dispositivo.');
    }
  }
  boardThemes.custom = saved;
  selectBoardTheme(config, name);
  return null;
}
