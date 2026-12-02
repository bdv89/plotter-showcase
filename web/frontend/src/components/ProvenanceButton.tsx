import { useState } from 'react';
import { getProvenance } from '../api/client';
import type { Provenance } from '../api/client';

const INTEGRITY: Record<string, string> = {
  match: '✓ unchanged since recorded',
  mismatch: '⚠ modified since recorded',
  not_declared: 'no recorded checksum',
};

// "2026-12-02T14:03:21+01:00" → "2026-12-02 14:03:21"
const when = (iso?: string) => (iso ? iso.slice(0, 19).replace('T', ' ') : '');

// Header control: which files this session was built from, and what an AI agent did in it.
// Read-only; everything shown is stored in the saved session (docs/PROVENANCE.md).
export function ProvenanceButton() {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<Provenance | null>(null);
  const [error, setError] = useState('');

  const show = async () => {
    setOpen(true);
    setData(null);
    setError('');
    try {
      setData(await getProvenance());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Cannot read the provenance');
    }
  };

  return (
    <>
      <button className="pool-button" onClick={show}
        title="Where the data come from (checksums, experiments) and what an AI agent did">
        Provenance
      </button>
      {open && (
        <div className="modal-overlay" onClick={() => setOpen(false)}>
          <div className="modal modal-provenance" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Provenance</h3>
              <button className="modal-close" onClick={() => setOpen(false)}>&times;</button>
            </div>
            <div className="modal-body">
              {error && <div className="modal-error">{error}</div>}
              {data && (
                <>
                  <div className="shortcut-title">Source files — session started {when(data.session_started)}</div>
                  <table className="provenance-table">
                    <thead><tr><th>File</th><th>Experiment</th><th>Sample</th><th>SHA-256</th><th>Integrity</th></tr></thead>
                    <tbody>
                      {data.files.map(f => (
                        <tr key={f.filename}>
                          <td>{f.filename}</td>
                          <td>{f.experiment?.experiment_id ?? '—'}</td>
                          <td>{f.experiment?.sample_id ?? '—'}</td>
                          <td title={f.sha256}><code>{f.sha256 ? `${f.sha256.slice(0, 12)}…` : 'unknown'}</code></td>
                          <td className={f.experiment?.integrity === 'mismatch' ? 'provenance-bad' : ''}>
                            {INTEGRITY[f.experiment?.integrity ?? ''] ?? '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="shortcut-title">AI agent journal</div>
                  {data.actions.length === 0 ? (
                    <p className="mcp-hint">No AI agent worked in this session.</p>
                  ) : (
                    <table className="provenance-table">
                      <thead><tr><th>Time</th><th>Client (declared)</th><th>Tool</th><th>Parameters</th><th>OK</th></tr></thead>
                      <tbody>
                        {data.actions.map((a, i) => (
                          <tr key={i}>
                            <td>{when(a.at)}</td>
                            <td>{a.client_name ?? 'unknown'} {a.client_version ?? ''}</td>
                            <td>{a.tool}</td>
                            <td className="provenance-params" title={a.params}><code>{a.params}</code></td>
                            <td className={a.ok ? '' : 'provenance-bad'}>{a.ok ? '✓' : '✗'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
