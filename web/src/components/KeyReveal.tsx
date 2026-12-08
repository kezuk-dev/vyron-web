import { useRef, useState } from "react";

/** La clé API, montrée une seule fois, avec les deux lignes à coller dans server.properties. */
export function KeyReveal({ apiKey, onClose }: { apiKey: string; onClose: () => void }) {
  const lines = `vyron-url=${window.location.origin}\nvyron-key=${apiKey}`;
  const [copied, setCopied] = useState(false);
  const pre = useRef<HTMLPreElement>(null);

  async function copy() {
    try {
      await navigator.clipboard.writeText(lines);
      setCopied(true);
    } catch {
      // Sans presse-papiers (page hors HTTPS) : le texte est sélectionné, Ctrl+C suffit.
      const range = document.createRange();
      if (pre.current) {
        range.selectNodeContents(pre.current);
        const sel = window.getSelection();
        sel?.removeAllRanges();
        sel?.addRange(range);
      }
    }
  }

  return (
    <div className="key-reveal" role="status">
      <h3>Copie ces lignes maintenant</h3>
      <p>
        Colle-les à la fin du <code>server.properties</code> de ton serveur, puis relance-le. Le site ne garde qu'une
        empreinte de la clé : elle ne sera plus affichée.
      </p>
      <pre ref={pre} className="snippet key-lines">
        <code>{lines}</code>
      </pre>
      <div className="row">
        <button className="btn primary small" onClick={copy}>
          {copied ? "Lignes copiées" : "Copier les lignes"}
        </button>
        <button className="btn ghost small" onClick={onClose}>
          C'est fait
        </button>
      </div>
    </div>
  );
}
