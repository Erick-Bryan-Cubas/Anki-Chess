import { mount } from 'svelte';
import '$scss/app.scss';
import defaultConfig from '$anki/default_config.json';
import TemplateConfig from '$components/TemplateConfig.svelte';
import { BOARD_THEMES } from '$utils/themeData';
import type { UserConfigOpts } from '$Types/UserConfig';
import { readTemplates, writeTemplates, type TemplateModel } from './templateSession';

let models = readTemplates();
const previewWindow = window as Window & {
  __ADDON_STATE__: TemplateModel[];
  pycmd: typeof pycmd;
};
previewWindow.__ADDON_STATE__ = structuredClone(models);
Object.assign(BOARD_THEMES, JSON.parse(sessionStorage.getItem('ankichess:review-preview-themes') ?? '{}'));

function editTemplates(action: string, data: { modelName: string; cardName: string; config?: UserConfigOpts }) {
  const model = models.find((entry) => entry.modelName === data.modelName);
  if (action === 'createNoteType') {
    if (model) throw new Error('Esse tipo de nota já existe.');
    models.push({ modelName: data.modelName, cards: [{ cardName: 'Card 1', config: { ...defaultConfig } }] });
  } else if (!model) {
    throw new Error('Tipo de nota indisponível.');
  } else if (action === 'addCard' && data.config) {
    if (model.cards.some((card) => card.cardName === data.cardName)) throw new Error('Esse cartão já existe.');
    model.cards.push({ cardName: data.cardName, config: data.config });
  } else if (action === 'deleteCard') {
    model.cards = model.cards.filter((card) => card.cardName !== data.cardName);
  } else if (action === 'deleteModel') {
    models = models.filter((entry) => entry !== model);
  }
}

// The manager uses the same commands as in Anki. The browser stores fixtures in the tab.
previewWindow.pycmd = (message, callback) => {
  const match = /^ankiChessFork:([^:]+):(.+)$/.exec(message);
  if (!match) return callback?.({ error: 'Comando de template indisponível.' });
  const [, action, raw] = match;
  try {
    const data = JSON.parse(raw);
    if (action === 'saveAll') models = data;
    else editTemplates(action, data);
    writeTemplates(models);
    if (action === 'saveAll') window.parent.postMessage('ankichess:preview-templates-saved', window.location.origin);
    callback?.({});
  } catch (error) {
    callback?.({ error: error instanceof Error ? error.message : String(error) });
  }
};

const target = document.getElementById('chessRs-root');
if (target) mount(TemplateConfig, { target });
