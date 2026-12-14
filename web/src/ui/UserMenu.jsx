// Naudotojo meniu (avataras): planas, likusios minutės, administravimas, atsijungimas.
// Bendras programos juostai ir studijos juostai.
import React, { useState } from "react";
import { Brain, Clock, Crown, FolderOpen, LogOut, ReceiptText, Sparkles } from "lucide-react";
import { useDismiss } from "./index.jsx";

export function planNumbers(user) {
  const out = [];
  if (user.minutes_left != null && user.plan === "premium") out.push([Clock, `${Math.floor(user.minutes_left)} min.`, "Liko video minučių šį mėnesį"]);
  if (user.ai_clips_left != null && user.plan !== "basic") out.push([Sparkles, `${user.ai_clips_left} AI`, "Liko AI kadrų šį mėnesį"]);
  return out;
}

export default function UserMenu({ user, onLogout, children }) {
  const [open, setOpen] = useState(false);
  const ref = useDismiss(open, setOpen);
  const initials = (user.name || user.username || "?").trim().split(/\s+/).map(w => w[0]).slice(0, 2).join("").toUpperCase();
  const go = h => { setOpen(false); window.location.hash = h; };
  return (
    <div className="who" ref={ref}>
      <button type="button" className="avatar" aria-haspopup="menu" aria-expanded={open} aria-label="Paskyros meniu"
              onClick={() => setOpen(!open)}>{initials}</button>
      {open && (
        <div className="menu" role="menu">
          <div className="menu-head">
            <b>{user.name}</b>
            {user.plan_title}
            {planNumbers(user).length > 0 && (
              <div className="plan-meter" style={{ marginTop: 6 }}>
                {planNumbers(user).map(([I, t, d]) => <span key={d} title={d}><I aria-hidden />{t}</span>)}
              </div>
            )}
          </div>
          <div className="menu-sep" />
          <button type="button" role="menuitem" className="menu-item" onClick={() => go("")}><FolderOpen aria-hidden />Mano projektai</button>
          {(user.features || {}).atmintis !== false && (
            <button type="button" role="menuitem" className="menu-item" onClick={() => go("#/atmintis")}><Brain aria-hidden />Studijos atmintis</button>
          )}
          {(user.features || {}).kainos !== false && (
            <button type="button" role="menuitem" className="menu-item" onClick={() => go("#/islaidos")}><ReceiptText aria-hidden />Išlaidos</button>
          )}
          {user.plan === "admin" && (
            <button type="button" role="menuitem" className="menu-item" onClick={() => go("#/admin")}><Crown aria-hidden />Klientai</button>
          )}
          {children && <><div className="menu-sep" />{children(() => setOpen(false))}</>}
          <div className="menu-sep" />
          <button type="button" role="menuitem" className="menu-item" onClick={onLogout}><LogOut aria-hidden />Atsijungti</button>
        </div>
      )}
    </div>
  );
}
