// Which server-side session this tab uses.
//
// Normal tabs share ONE session per browser (localStorage): every tab shows the same work.
// A tab opened from a share link (?share=<token>) gets a session of its OWN (sessionStorage,
// per tab): loading the shared snapshot must never replace the user's usual session in the
// other tabs. The per-tab id survives a reload of that tab, so its copy stays put.

export const LOCAL_KEY = 'plotter-session-id';
export const TAB_KEY = 'plotter-tab-session-id';

interface KeyValueStore {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export function shareTokenFrom(search: string): string | null {
  return new URLSearchParams(search).get('share');
}

export function newSessionId(): string {
  return crypto.randomUUID?.() ?? `s-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function resolveSessionId(
  local: KeyValueStore,
  tab: KeyValueStore,
  search: string,
  makeId: () => string = newSessionId,
): string {
  const tabId = tab.getItem(TAB_KEY);
  if (tabId) return tabId;
  if (shareTokenFrom(search)) {
    const id = makeId();
    tab.setItem(TAB_KEY, id);
    return id;
  }
  let id = local.getItem(LOCAL_KEY);
  if (!id) {
    id = makeId();
    local.setItem(LOCAL_KEY, id);
  }
  return id;
}
