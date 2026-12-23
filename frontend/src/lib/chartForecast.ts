export interface ChartForecast {
  prediction: 'Long' | 'Short' | 'Hold';
  source: 'market' | 'pattern' | 'vision';
  entry_price: number | null;
  exit_price: number | null;
  symbol: string | null;
  rationale?: string | null;
  gemini_status?: string | null;
}

export const chartSource = {
  vision: 'Gemini chart analysis',
  pattern: 'Local candle pattern estimate',
  market: 'Ticker match · Market forecast',
};

export function providerNotice(status: ChartForecast['gemini_status']) {
  switch (status) {
    case 'ok':
    case 'not_configured':
    case undefined:
    case null: return null;
    case 'blocked_key': return 'Google blocked the Gemini key as leaked. Replace it in backend/.env.';
    case 'access_denied': return 'Gemini denied access. Check the API key and project permissions.';
    case 'model_unavailable': return 'The configured Gemini model is unavailable.';
    case 'quota': return 'Gemini usage limit reached.';
    case 'unreadable': return 'Gemini could not verify this chart.';
    default: return 'Gemini is temporarily unavailable.';
  }
}
