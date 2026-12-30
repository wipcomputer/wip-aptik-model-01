// Shared by index.html, setup.html and unlock.html.
// Every /api call carries the per-launch token the server put in this page (it
// refuses calls without it), and state changes are JSON (see server.py)
const TOKEN = (() => {
  let t = (document.querySelector('meta[name="wallvol-token"]') || {}).content || '';
  // The setup QR link carries the token (?t=). Keep it for this tab only (so a reload still
  // works) and take it out of the address bar and this tab's back / forward entry (the
  // browser's own history still recorded the first URL when the page loaded).
  try { if (t) sessionStorage.setItem('wallvol.t', t); else t = sessionStorage.getItem('wallvol.t') || ''; } catch {}
  const url = new URL(location.href);
  if (url.searchParams.has('t')) { url.searchParams.delete('t'); history.replaceState(history.state, '', url); }
  return t;
})();
{
  const plainFetch = window.fetch.bind(window);
  window.fetch = (url, opts = {}) => {
    if (typeof url === 'string' && url.startsWith('/api/')) {
      const headers = new Headers(opts.headers || {});
      headers.set('X-Wallvol-Token', TOKEN);
      const method = (opts.method || 'GET').toUpperCase();
      if (method !== 'GET' && method !== 'HEAD') {
        headers.set('Content-Type', 'application/json');
        if (opts.body === undefined) opts = { ...opts, body: '{}' };
      }
      opts = { ...opts, headers };
    }
    return plainFetch(url, opts);
  };
}
