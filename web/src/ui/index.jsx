// Daugkartinio naudojimo UI komponentai. Stiliai – ui/components.css, žetonai – ui/tokens.css.
// Ikonėlės – tik iš „lucide-react“ (jokių emoji vietoje ikonėlių). Taisyklės – DESIGN.md.
import React, { useEffect, useRef, useState } from "react";
import { Check, CircleAlert, CircleCheck, LoaderCircle, X } from "lucide-react";

// Mygtukas su ikonėle ir įkėlimo būsena. variant: "primary" | "accent" | "ghost" | "danger" | undefined (antrinis)
export function Button({ icon: Icon, children, variant, size, loading, className = "", tip, ...rest }) {
  const cls = ["btn", variant, size, loading ? "is-loading" : "", className].filter(Boolean).join(" ");
  return (
    <button type="button" className={cls} data-tip={tip} aria-busy={loading || undefined} {...rest}>
      {loading ? <LoaderCircle className="spin" aria-hidden /> : Icon ? <Icon aria-hidden /> : null}
      {children}
    </button>
  );
}

// Mygtukas tik su ikonėle: privalomas label (patarimas ir ekrano skaitytuvams)
export function IconButton({ icon: Icon, label, on, size, tipPos, className = "", danger, ...rest }) {
  const cls = ["icon-btn", size, on ? "on" : "", danger ? "danger" : "", className].filter(Boolean).join(" ");
  return (
    <button type="button" className={cls} aria-label={label} data-tip={label} data-tip-pos={tipPos}
            aria-pressed={on === undefined ? undefined : !!on} {...rest}>
      <Icon aria-hidden />
    </button>
  );
}

export function Switch({ on, onChange, title, desc, disabled }) {
  const toggle = () => !disabled && onChange(!on);
  return (
    <div className="switch" role="switch" aria-checked={!!on} aria-disabled={disabled || undefined} tabIndex={disabled ? -1 : 0}
         onClick={toggle} onKeyDown={e => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); toggle(); } }}>
      <div className="txt"><b>{title}</b>{desc && <span>{desc}</span>}</div>
      <div className={"toggle" + (on ? " on" : "")} aria-hidden />
    </div>
  );
}

export function Chips({ items, value, onChange, label }) {
  return (
    <div className="chips" role="radiogroup" aria-label={label}>
      {items.map(([k, text]) => (
        <button key={k} type="button" role="radio" aria-checked={value === k} className={"chip" + (value === k ? " on" : "")}
                onClick={() => onChange(k)}>{text}</button>
      ))}
    </div>
  );
}

export function Segmented({ items, value, onChange, label }) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {items.map(([k, text, Icon]) => (
        <button key={k} type="button" aria-pressed={value === k} onClick={() => onChange(k)}>
          {Icon && <Icon aria-hidden />}{text}
        </button>
      ))}
    </div>
  );
}

export function Tile({ src, label, on, onClick, multi }) {
  const [loaded, setLoaded] = useState(false);
  return (
    <button className={"tile" + (on ? " on" : "")} onClick={onClick} title={label} type="button" aria-pressed={!!on}>
      <div className="img">
        {!loaded && <div className="shimmer" />}
        <img src={src} alt="" loading="lazy" onLoad={() => setLoaded(true)} style={{ opacity: loaded ? 1 : 0 }} />
        {multi && <span className="tick"><Check aria-hidden /></span>}
      </div>
      <div className="name">{label}</div>
    </button>
  );
}

// Slankiklis: rodo reikšmę iškart, į serverį siunčia tik atleidus
export function Slider({ label, value, min, max, step = 1, unit = "%", onInput, onCommit }) {
  const commit = e => onCommit(+e.target.value);
  return (
    <div className="field">
      <label className="row" style={{ justifyContent: "space-between" }}>
        <span>{label}</span><span style={{ fontVariantNumeric: "tabular-nums" }}>{value}{unit}</span>
      </label>
      <input className="range" type="range" min={min} max={max} step={step} value={value} aria-label={label}
             onChange={e => onInput(+e.target.value)} onMouseUp={commit} onTouchEnd={commit} onKeyUp={commit} />
    </div>
  );
}

export function ErrorAlert({ children, onClose }) {
  if (!children) return null;
  return (
    <div className="alert" role="alert">
      <CircleAlert aria-hidden />
      <span className="msg">{children}</span>
      {onClose && <IconButton icon={X} label="Uždaryti" size="sm" onClick={onClose} />}
    </div>
  );
}

export function Toast({ children }) {
  if (!children) return null;
  return <div className="toast" role="status" aria-live="polite"><CircleCheck aria-hidden />{children}</div>;
}

export function EmptyState({ icon: Icon, title, children, action }) {
  return (
    <div className="empty-state">
      {Icon && <Icon aria-hidden />}
      {title && <b>{title}</b>}
      {children && <div className="hint">{children}</div>}
      {action}
    </div>
  );
}

// Iššokantis meniu: užsidaro paspaudus šalia ar Escape
export function useDismiss(open, setOpen) {
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const onDown = e => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    const onKey = e => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("pointerdown", onDown); document.removeEventListener("keydown", onKey); };
  }, [open, setOpen]);
  return ref;
}

export function fmtTime(t) {
  const m = Math.floor(t / 60), s = Math.floor(t % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}
