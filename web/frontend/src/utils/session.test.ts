import { describe, expect, it } from 'vitest';
import { LOCAL_KEY, TAB_KEY, resolveSessionId, shareTokenFrom } from './session';

function store(init: Record<string, string> = {}) {
  const m = new Map(Object.entries(init));
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => { m.set(k, v); }, m };
}

let n = 0;
const makeId = () => `id-${++n}`;

describe('resolveSessionId', () => {
  it('normal tab: one session per browser, created once', () => {
    const local = store();
    const first = resolveSessionId(local, store(), '', makeId);
    expect(resolveSessionId(local, store(), '', makeId)).toBe(first);
    expect(local.m.get(LOCAL_KEY)).toBe(first);
  });

  it('share link: the tab gets its own session and the browser session is left alone', () => {
    const local = store({ [LOCAL_KEY]: 'usual' });
    const tab = store();
    const id = resolveSessionId(local, tab, '?share=abc', makeId);
    expect(id).not.toBe('usual');
    expect(tab.m.get(TAB_KEY)).toBe(id);
    expect(local.m.get(LOCAL_KEY)).toBe('usual');
  });

  it('reloading the shared tab (link already removed from the URL) keeps its copy', () => {
    const tab = store({ [TAB_KEY]: 'copy' });
    expect(resolveSessionId(store({ [LOCAL_KEY]: 'usual' }), tab, '', makeId)).toBe('copy');
  });

  it('another tab of the same browser still finds the usual session', () => {
    const local = store({ [LOCAL_KEY]: 'usual' });
    resolveSessionId(local, store(), '?share=abc', makeId);
    expect(resolveSessionId(local, store(), '', makeId)).toBe('usual');
  });

  it('reads the token from the query string', () => {
    expect(shareTokenFrom('?share=Ab_9-x')).toBe('Ab_9-x');
    expect(shareTokenFrom('?other=1')).toBeNull();
  });
});
