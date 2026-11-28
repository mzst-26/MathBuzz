// The Share dialog: export the course as a file, or switch on a link for 15 minutes on the local network.
import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { LanInfo, SharingApi } from "./api";
import { MAX_BYTES, qrSvg } from "./qr";
import { clockText } from "./text";
import "./sharing.css";

const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** The QR code of a link as an image, drawn on this machine. */
export function QrImage({ text }: { text: string }) {
  const src = useMemo(() => {
    if (new TextEncoder().encode(text).length > MAX_BYTES) return "";
    return `data:image/svg+xml;utf8,${encodeURIComponent(qrSvg(text, 4))}`;
  }, [text]);
  if (!src) return <p className="sh-note">The link is too long for a QR code. Type it in instead.</p>;
  return <img className="sh-qr" src={src} alt={`QR code of the link ${text}`} width={220} height={220} />;
}

export function ShareDialog({ spaceId, title, api, onClose }: {
  spaceId: string; title: string; api: SharingApi; onClose: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [needPartial, setNeedPartial] = useState(false);
  const [saved, setSaved] = useState("");
  const [lan, setLan] = useState<LanInfo>({ active: false });
  const [left, setLeft] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const id = useId();

  useEffect(() => { box.current?.focus(); }, []);
  // a link started earlier stays visible, and it is switched off when the dialog closes
  useEffect(() => {
    let live = true;
    api.lanStatus().then((s) => { if (live) setLan(s); }).catch(() => undefined);
    return () => { live = false; };
  }, [api]);
  useEffect(() => {
    if (!lan.active || lan.expiresAt === undefined) return undefined;
    const tick = () => {
      const s = (lan.expiresAt as number) - Date.now() / 1000;
      setLeft(s);
      if (s <= 0) setLan({ active: false });
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [lan.active, lan.expiresAt]);

  const download = async (partial: boolean) => {
    setBusy(true); setErr(""); setSaved("");
    try {
      const { blob, filename } = await api.exportCourse(spaceId, partial);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = filename;
      document.body.appendChild(a); a.click(); a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 10000);
      setSaved(filename);
      setNeedPartial(false);
    } catch (e) {
      const msg = errText(e);
      setErr(msg);
      setNeedPartial(/still being built/i.test(msg));
    } finally { setBusy(false); }
  };

  const startLan = async (partial: boolean) => {
    setBusy(true); setErr("");
    try { setLan(await api.lanStart(spaceId, partial)); }
    catch (e) {
      const msg = errText(e);
      setErr(msg);
      setNeedPartial(/still being built/i.test(msg));
    } finally { setBusy(false); }
  };
  const stopLan = async () => {
    try { setLan(await api.lanStop()); } catch (e) { setErr(errText(e)); }
  };
  const close = () => { if (lan.active) void api.lanStop().catch(() => undefined); onClose(); };

  return (
    <div className="sh-overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div className="sh-dialog" role="dialog" aria-modal="true" aria-labelledby={`${id}-h`} tabIndex={-1} ref={box}
        onKeyDown={(e) => { if (e.key === "Escape") close(); }}>
        <div className="sh-head">
          <h3 id={`${id}-h`}>Share “{title}”</h3>
          <button type="button" className="sh-x" aria-label="Close" onClick={close}>×</button>
        </div>
        <p className="sh-note">
          A course file holds the course only: its text, diagrams, exercises, concept map and pictures. Your chats,
          memory, progress, feedback, notes, settings and videos are never in it.
        </p>
        {err && <p className="sh-err" role="alert">{err}</p>}
        {needPartial && (
          <p className="sh-note">
            <button type="button" disabled={busy} onClick={() => void download(true)}>Export the finished part only</button>
          </p>
        )}

        <section className="sh-block" aria-labelledby={`${id}-f`}>
          <h4 id={`${id}-f`}>Save as a file</h4>
          <p className="sh-note">Send the file any way you like; they open it with Import.</p>
          <button type="button" className="primary" disabled={busy} onClick={() => void download(false)}>
            {busy ? "Working…" : "Save course file"}
          </button>
          {saved && <p className="sh-ok" role="status">Saved {saved}</p>}
        </section>

        <section className="sh-block" aria-labelledby={`${id}-l`}>
          <h4 id={`${id}-l`}>Link on this network (optional)</h4>
          {!lan.active && (
            <>
              <p className="sh-note">
                Off until you switch it on. It opens one download link for 15 minutes that anyone on the same Wi-Fi or
                cable network can use. The link is not encrypted, so only use it on a network you trust.
              </p>
              <button type="button" disabled={busy} onClick={() => void startLan(false)}>Switch the link on</button>
            </>
          )}
          {lan.active && lan.url && (
            <div className="sh-lan">
              <QrImage text={lan.url} />
              <div>
                <p><a href={lan.url}>{lan.url}</a></p>
                <p className="sh-note" role="timer">Switches off in {clockText(left)}. Downloads so far: {lan.downloads ?? 0}.</p>
                <button type="button" onClick={() => void stopLan()}>Switch the link off</button>
              </div>
            </div>
          )}
        </section>
        <div className="sh-actions"><button type="button" onClick={close}>Done</button></div>
      </div>
    </div>
  );
}
