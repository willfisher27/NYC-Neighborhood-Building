// URLs for the site's precomputed data (web/public/data, written by the pipeline).
// Each build stamps the data version (meta.json built_at) into the bundle and every data URL,
// so after a deploy the browser can't pair new code with an older cached copy of the data
// (that mismatch made address lookup say a lot wasn't in PLUTO, 2026-12-09).
declare const __DATA_VERSION__: string

export const dataUrl = (path: string) => `/data/${path}?v=${encodeURIComponent(__DATA_VERSION__)}`
