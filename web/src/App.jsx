import React, { useEffect, useState } from "react";
import { api, getToken, setToken } from "./api.js";
import Login from "./Login.jsx";
import Projects from "./Projects.jsx";
import Editor from "./Editor.jsx";
import Admin from "./Admin.jsx";
import Memory from "./Memory.jsx";
import { Spending } from "./rescue/Costs.jsx";
import Longform from "./Longform.jsx";
import Reset from "./Reset.jsx";
import { Terms, Privacy, Refund } from "./Legal.jsx";
import Landing, { Pricing } from "./Landing.jsx";
import UserMenu, { planNumbers } from "./ui/UserMenu.jsx";

// Paprastas maršrutizavimas per # (veikia be serverio nustatymų): #/ – projektai, #/p/<id> – redaktorius
function useRoute() {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const f = () => setHash(window.location.hash);
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  const m = hash.match(/^#\/p\/([a-f0-9]{12})/);
  if (hash.startsWith("#/admin")) return { page: "admin" };
  if (hash.startsWith("#/atmintis")) return { page: "memory" };
  if (hash.startsWith("#/islaidos")) return { page: "spending" };
  const lf = hash.match(/^#\/iskarpos(?:\/([a-f0-9]{12}))?/);
  if (lf) return { page: "longform", id: lf[1] || null };
  if (hash.startsWith("#/terms")) return { page: "terms" };
  if (hash.startsWith("#/privacy")) return { page: "privacy" };
  if (hash.startsWith("#/refund")) return { page: "refund" };
  if (hash.startsWith("#/pricing")) return { page: "pricing" };
  if (hash.startsWith("#/home")) return { page: "home" };
  if (hash.startsWith("#/login")) return { page: "login" };
  if (hash.startsWith("#/register")) return { page: "register" };
  const r = hash.match(/^#\/reset\/([\w-]+)/);
  if (r) return { page: "reset", token: r[1] };
  return m ? { page: "editor", id: m[1] } : { page: "projects" };
}

export default function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(!!getToken());
  const route = useRoute();

  useEffect(() => {
    if (getToken()) {
      api("/me").then(setUser).catch(() => setToken("")).finally(() => setChecking(false));
    }
    const out = () => setUser(null);
    window.addEventListener("logout", out);
    return () => window.removeEventListener("logout", out);
  }, []);

  if (checking) return null;
  if (route.page === "terms") return <Terms />;       // viešai – ir neprisijungus
  if (route.page === "privacy") return <Privacy />;
  if (route.page === "refund") return <Refund />;
  if (route.page === "pricing") return <Pricing user={user} />;
  if (route.page === "home") return <Landing user={user} />;
  if (route.page === "reset") return <Reset token={route.token} onLogin={u => setUser(u)} />;
  const onLogin = u => { setUser(u); if (/^#\/(login|register)/.test(window.location.hash)) window.location.hash = ""; };
  if (!user && (route.page === "login" || route.page === "register"))
    return <Login key={route.page} initialMode={route.page} onLogin={onLogin} />;
  if (!user) return <Landing user={null} />;
  if (route.page === "login" || route.page === "register") { window.location.hash = ""; return null; }

  const logout = () => { setToken(""); setUser(null); window.location.hash = ""; };
  const on = k => (user.features || {})[k] !== false;  // serveryje išjungtos funkcijos nerodomos
  if (route.page === "editor") return <Editor key={route.id} id={route.id} user={user} onLogout={logout} />;
  return (
    <>
      <header className="topbar">
        <a className="brand" href="#/" aria-label="Mano projektai">
          <img src="/logo.svg" alt="" />
          <b>Reels studija</b>
        </a>
        <div className="spacer" />
        <div className="plan-meter hide-compact">
          {planNumbers(user).map(([I, t, d]) => <span key={d} title={d}><I aria-hidden />{t}</span>)}
        </div>
        <UserMenu user={user} onLogout={logout} />
      </header>
      {route.page === "admin" && user.plan === "admin" ? <Admin me={user} />
        : route.page === "memory" && on("atmintis") ? <Memory />
        : route.page === "spending" && on("kainos") ? <Spending />
        : route.page === "longform" && on("iskarpos") ? <Longform key={route.id || "new"} pid={route.id} user={user} />
        : <Projects user={user} onUserChange={() => api("/me").then(setUser)} />}
    </>
  );
}
