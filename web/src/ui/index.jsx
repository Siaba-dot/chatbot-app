// Daugkartinio naudojimo UI komponentai. Stiliai – ui/components.css, žetonai – ui/tokens.css.
// Ikonėlės – tik iš „lucide-react“ (jokių emoji vietoje ikonėlių). Taisyklės – DESIGN.md.
import React, { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown, CircleAlert, CircleCheck, Info, LoaderCircle, X } from "lucide-react";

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

// desc – trumpa būsena po pavadinimu (pvz. įspėjimas); info – papildomas paaiškinimas informacinėje ikonėlėje
export function Switch({ on, onChange, title, desc, info, disabled }) {
  const toggle = () => !disabled && onChange(!on);
  return (
    <div className="switch" role="switch" aria-checked={!!on} aria-disabled={disabled || undefined} tabIndex={disabled ? -1 : 0}
         onClick={toggle} onKeyDown={e => { if (e.target === e.currentTarget && (e.key === " " || e.key === "Enter")) { e.preventDefault(); toggle(); } }}>
      <div className="txt"><b>{title}{info && <InfoTip>{info}</InfoTip>}</b>{desc && <span>{desc}</span>}</div>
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

// Informacinė ikonėlė: papildomas paaiškinimas rodomas užvedus pelę, fokusavus ar paspaudus (telefone).
// Patarimas piešiamas virš visko (portal, position: fixed), todėl jo nenukerpa slenkantis skydelis.
export function InfoTip({ children, label = "Daugiau informacijos" }) {
  const [box, setBox] = useState(null);
  const ref = useRef(null);
  const tipId = useId();
  const show = () => {
    const r = ref.current.getBoundingClientRect();
    const w = Math.min(260, window.innerWidth - 16);
    const left = Math.max(8, Math.min(r.left - 10, window.innerWidth - w - 8));
    // apačioje mažai vietos – rodom virš ikonėlės
    setBox(r.bottom + 140 > window.innerHeight
      ? { left, bottom: window.innerHeight - r.top + 6, maxWidth: w } : { left, top: r.bottom + 6, maxWidth: w });
  };
  const hide = () => setBox(null);
  useEffect(() => {
    if (!box) return undefined;
    const close = () => setBox(null);
    window.addEventListener("scroll", close, true);
    window.addEventListener("resize", close);
    return () => { window.removeEventListener("scroll", close, true); window.removeEventListener("resize", close); };
  }, [box]);
  return (
    <>
      <button ref={ref} type="button" className="info-tip" aria-label={label} aria-describedby={box ? tipId : undefined}
              onMouseEnter={show} onMouseLeave={hide} onFocus={show} onBlur={hide}
              onClick={e => { e.stopPropagation(); box ? hide() : show(); }}
              onKeyDown={e => { e.stopPropagation(); if (e.key === "Escape") hide(); }}>
        <Info aria-hidden />
      </button>
      {box && createPortal(
        <div id={tipId} role="tooltip" className="info-pop" style={box}>{children}</div>,
        document.body)}
    </>
  );
}

// Išskleidžiama sekcija: antraštė – mygtukas; būsena prisimenama (localStorage pagal raktą)
export function Collapsible({ id, title, info, aside, children, defaultOpen = true }) {
  const key = "studio_grp_" + id;
  const [open, setOpen] = useState(() => {
    try { const v = localStorage.getItem(key); return v === null ? defaultOpen : v === "1"; } catch (e) { return defaultOpen; }
  });
  const bodyId = useId();
  const toggle = () => {
    setOpen(o => { try { localStorage.setItem(key, o ? "0" : "1"); } catch (e) { /* privatus langas */ } return !o; });
  };
  return (
    <section className={"group collapsible" + (open ? " open" : "")}>
      <div className="group-title">
        <button type="button" className="group-toggle" aria-expanded={open} aria-controls={bodyId} onClick={toggle}>
          <ChevronDown aria-hidden /><h3>{title}</h3>
        </button>
        {info && <InfoTip>{info}</InfoTip>}
        {aside}
      </div>
      <div id={bodyId} className="group-body" hidden={!open}>{children}</div>
    </section>
  );
}

// Tempiama riba skydelio dydžiui keisti (pelė, lietimas, klaviatūra: rodyklės; dukart spustelėjus – numatytasis dydis).
// axis "x": tempiant kairėn reikšmė didėja (dešinysis skydelis); axis "y": tempiant aukštyn didėja (laiko juosta).
export function ResizeHandle({ axis, value, min, max, onChange, onReset, label }) {
  const start = useRef(null);
  const clamp = v => Math.round(Math.max(min, Math.min(max, v)));
  function down(e) {
    if (e.button !== 0) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    start.current = { p: axis === "x" ? e.clientX : e.clientY, v: value };
    document.documentElement.classList.add("is-resizing", axis === "x" ? "resize-x" : "resize-y");
  }
  function moveP(e) {
    if (!start.current) return;
    const d = (axis === "x" ? e.clientX : e.clientY) - start.current.p;
    onChange(clamp(start.current.v - d));
  }
  function up(e) {
    if (start.current && e && e.currentTarget) e.currentTarget.blur();  // pelės tempimas neturi palikti fokuso žymės
    start.current = null;
    document.documentElement.classList.remove("is-resizing", "resize-x", "resize-y");
  }
  function key(e) {
    const step = e.shiftKey ? 48 : 16;
    const grow = axis === "x" ? "ArrowLeft" : "ArrowUp", shrink = axis === "x" ? "ArrowRight" : "ArrowDown";
    if (e.key === grow) { e.preventDefault(); onChange(clamp(value + step)); }
    else if (e.key === shrink) { e.preventDefault(); onChange(clamp(value - step)); }
    else if (e.key === "Home") { e.preventDefault(); onReset(); }
  }
  return (
    <div className={"resize-handle " + axis} role="separator" tabIndex={0} aria-label={label}
         aria-orientation={axis === "x" ? "vertical" : "horizontal"} aria-valuemin={min} aria-valuemax={max} aria-valuenow={value}
         onPointerDown={down} onPointerMove={moveP} onPointerUp={up} onPointerCancel={up} onLostPointerCapture={up}
         onDoubleClick={onReset} onKeyDown={key} />
  );
}

// Išskleidžiamas pasirinkimas (meniu su radio punktais), pvz. peržiūros mastelis
export function Dropdown({ label, items, value, onChange, display, tip }) {
  const [open, setOpen] = useState(false);
  const ref = useDismiss(open, setOpen);
  return (
    <div className="dropdown" ref={ref}>
      <button type="button" className="btn small ghost dropdown-btn" aria-haspopup="menu" aria-expanded={open} aria-label={label}
              data-tip={open ? undefined : tip} onClick={() => setOpen(!open)}>
        <span>{display}</span><ChevronDown aria-hidden />
      </button>
      {open && (
        <div className="menu dropdown-menu" role="menu" aria-label={label}>
          {items.map(([k, text]) => (
            <button key={k} type="button" role="menuitemradio" aria-checked={value === k} className="menu-item"
                    onClick={() => { onChange(k); setOpen(false); }}>
              <Check aria-hidden className={value === k ? "" : "invisible"} />{text}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// Nuostata, prisimenama naršyklėje (studijos išdėstymas: pločiai, mastelis)
export function usePref(name, initial) {
  const key = "studio_" + name;
  const [v, setV] = useState(() => {
    try { const x = localStorage.getItem(key); return x === null ? initial : JSON.parse(x); } catch (e) { return initial; }
  });
  const set = next => {
    setV(next);
    try { if (next === null) localStorage.removeItem(key); else localStorage.setItem(key, JSON.stringify(next)); } catch (e) { /* privatus langas */ }
  };
  return [v, set];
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

// Trumpa trukmė klipams: „3,5 s“ (iki minutės), toliau – „1:05“
export function fmtDur(t) {
  if (t >= 60) return fmtTime(t);
  return (Math.round(t * 10) / 10).toLocaleString("lt-LT", { maximumFractionDigits: 1 }) + " s";
}

export function fmtTime(t) {
  const m = Math.floor(t / 60), s = Math.floor(t % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}
