import defaultConfig from '$anki/default_config.json';
import type { UserConfigOpts } from '$Types/UserConfig';

export interface TemplateModel {
  modelName: string;
  cards: { cardName: string; config: UserConfigOpts }[];
}

export const reviewTemplate = { modelName: 'AnkiChess', cardName: 'Card 1' };
const storageKey = 'ankichess:review-preview-templates';

export function reviewerCard(models: TemplateModel[]) {
  return models.find((model) => model.modelName === reviewTemplate.modelName)
    ?.cards.find((card) => card.cardName === reviewTemplate.cardName);
}

export function readTemplates(): TemplateModel[] {
  const stored = sessionStorage.getItem(storageKey);
  if (stored) {
    const models = JSON.parse(stored) as TemplateModel[];
    for (const model of models) {
      for (const card of model.cards) {
        const { previewMistakeLimit, ...config } = card.config as UserConfigOpts & { previewMistakeLimit?: number };
        card.config = { ...defaultConfig, ...config };
        if (previewMistakeLimit !== undefined && config.limitErrorsPerCard === undefined) {
          card.config.limitErrorsPerCard = true;
          card.config.errorsPerCard = previewMistakeLimit;
        }
      }
    }
    return models;
  }
  return [
    {
      modelName: reviewTemplate.modelName,
      cards: [{ cardName: reviewTemplate.cardName, config: { ...defaultConfig, limitErrorsPerCard: true } }],
    },
    {
      modelName: 'AnkiChess — Repertório',
      cards: [
        { cardName: 'Brancas', config: { ...defaultConfig } },
        { cardName: 'Pretas', config: { ...defaultConfig, flipBoard: true } },
      ],
    },
  ];
}

export function writeTemplates(models: TemplateModel[]) {
  sessionStorage.setItem(storageKey, JSON.stringify(models));
}
