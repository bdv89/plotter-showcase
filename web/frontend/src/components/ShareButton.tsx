import { useState } from 'react';
import { createShare } from '../api/client';
import { copyToClipboard } from '../utils/clipboard';
import { poolPayload } from '../utils/pool';

// Header control: freeze the current session into a share link (api/share.py). The recipient
// opens the link and gets the same data, figure, processing and extractions, ready to explore,
// in a tab of their own — their usual session is untouched (utils/session.ts).
export function ShareButton() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [link, setLink] = useState('');
  const [note, setNote] = useState('');

  const share = async () => {
    if (open) { setOpen(false); return; }
    setOpen(true);
    setBusy(true);
    setLink('');
    setNote('');
    try {
      const res = await createShare(poolPayload());
      setLink(`${window.location.origin}${import.meta.env.BASE_URL}?share=${res.token}`);
      setNote(`Snapshot of ${res.files} file(s)${res.expires ? `, valid until ${res.expires}` : ''}. `
        + 'Later changes are not included; the recipient gets a copy.');
      console.log('🟢 share', { files: res.files, expires: res.expires });
    } catch (err) {
      setNote(err instanceof Error ? err.message : 'Share failed');
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    const ok = await copyToClipboard(link);
    setNote(ok ? 'Link copied.' : 'Select the link and copy it (Ctrl+C).');
  };

  return (
    <div className="folder-watch">
      <button
        className="pool-button"
        onClick={share}
        title="Create a link to a snapshot of this session: whoever opens it gets the same data and figure, ready to explore"
      >
        Share
      </button>
      {open && (
        <div className="watch-panel">
          {busy ? (
            <span className="watch-hint">Creating the link…</span>
          ) : (
            <>
              {link && (
                <>
                  <input className="share-link" readOnly value={link} onFocus={e => e.currentTarget.select()} />
                  <button className="apply-button" onClick={copy}>Copy</button>
                </>
              )}
              <span className="watch-hint">{note}</span>
            </>
          )}
        </div>
      )}
    </div>
  );
}
