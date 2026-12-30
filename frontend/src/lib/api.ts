// Vercel routes /api and /ws on the page's origin. Local dev uses two ports.
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ||
  (process.env.NODE_ENV === 'development' ? 'http://127.0.0.1:8000' : '')).replace(/\/+$/, '');

// Leave space for multipart headers under Vercel's 4.5 MB request limit.
export const MAX_FILE_SIZE_MB = API_URL ? 10 : 4;

// Cross-origin pages cannot set this header without a successful preflight.
export const CHART_HEADERS = { 'X-Market-Request': 'chart' };
export const CHART_PRIVACY = 'Charts may be sent to Google Gemini and used to improve its products. Remove personal and account details.';

export function stockSocketUrl(origin: string) {
  const url = new URL(`${API_URL}/ws/stock-updates`, origin);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  return url.href;
}
