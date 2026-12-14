// Žiūrovo režimas: telefono rėmas, platformos sąsajos simuliacija ir saugių zonų sluoksnis.
// Sąsaja piešiama pagal serverio zonas (viewer_zones.py) – tai SIMULIACIJA, ne platformų ženklai ar logotipai.
import React, { forwardRef } from "react";
import {
  Bell, Bookmark, Camera, Clapperboard, Heart, House, Inbox, ListVideo, Menu, MessageCircle, MessageSquare, MoreHorizontal,
  MoreVertical, Music2, Plus, Repeat2, Search, Send, Share2, Store, ThumbsDown, ThumbsUp, User, Users, Zap,
} from "lucide-react";

export const PLATFORMS = [["tiktok", "TikTok"], ["instagram", "Instagram"], ["facebook", "Facebook"], ["youtube", "YouTube"]];

// Veiksmų mygtukai dešinėje: [ikonėlė, užrašas]. Skaičių nerodome – jie būtų išgalvoti.
const RAIL = {
  tiktok: [[Heart, "Patinka"], [MessageCircle, "Komentarai"], [Bookmark, "Išsaugoti"], [Share2, "Dalintis"]],
  instagram: [[Heart, "Patinka"], [MessageCircle, "Komentarai"], [Repeat2, "Perskelbti"], [Send, "Siųsti"], [MoreHorizontal, ""]],
  facebook: [[ThumbsUp, "Patinka"], [MessageCircle, "Komentarai"], [Share2, "Dalintis"], [Bookmark, "Išsaugoti"], [MoreHorizontal, ""]],
  youtube: [[ThumbsUp, "Patinka"], [ThumbsDown, "Nepatinka"], [MessageSquare, "Komentarai"], [Share2, "Dalintis"], [Repeat2, "Remiksas"]],
};
const NAV = {
  tiktok: [[House, "Pradžia"], [Users, "Draugai"], [Plus, "", "create"], [Inbox, "Gautieji"], [User, "Profilis"]],
  instagram: [[House, ""], [Search, ""], [Plus, ""], [Clapperboard, ""], [User, ""]],
  facebook: [[House, ""], [Clapperboard, ""], [Users, ""], [Store, ""], [Bell, ""], [Menu, ""]],
  youtube: [[House, "Pradžia"], [Zap, "Shorts"], [Plus, "", "create"], [ListVideo, "Prenumeratos"], [User, "Jūs"]],
};
const FOLLOW = { tiktok: null, instagram: "Sekti", facebook: "Sekti", youtube: "Prenumeruoti" };

function Top({ platform }) {
  if (platform === "tiktok") return (
    <div className="pu-top tiktok"><span className="tabs"><span>Sekami</span><b>Jums</b></span><Search className="end" aria-hidden /></div>
  );
  if (platform === "instagram") return <div className="pu-top"><b className="title">Reels</b><Camera className="end" aria-hidden /></div>;
  if (platform === "facebook") return <div className="pu-top"><b className="title">Reels</b><Search className="end" aria-hidden /><User aria-hidden /></div>;
  return <div className="pu-top"><span /><Search className="end" aria-hidden /><MoreVertical aria-hidden /></div>;
}

// Platformos sąsaja virš video (pointer-events: none – video valdomas per mūsų valdiklius)
export function PlatformUI({ platform, handle, caption, tags }) {
  const name = (handle || "jūsų_paskyra").replace(/^@/, "");
  const follow = FOLLOW[platform];
  return (
    <div className={"pu pu-" + platform} aria-hidden>
      <Top platform={platform} />
      <div className="pu-rail">
        {platform === "tiktok" && <span className="pu-avatar big"><i>{name[0]}</i><b><Plus /></b></span>}
        {RAIL[platform].map(([I, label], k) => (
          <span key={k} className="pu-act"><I />{label && <small>{label}</small>}</span>
        ))}
        {platform !== "youtube" && <span className="pu-disc"><Music2 /></span>}
        {platform === "youtube" && <span className="pu-avatar sq"><i>{name[0]}</i></span>}
      </div>
      <div className="pu-bottom">
        <div className="pu-who">
          {platform !== "tiktok" && <span className="pu-avatar"><i>{name[0]}</i></span>}
          <b>{platform === "youtube" ? "@" + name : name}</b>
          {follow && <span className="pu-follow">{follow}</span>}
        </div>
        {caption && <p className="pu-cap">{caption}</p>}
        {tags && tags.length > 0 && <p className="pu-tags">{tags.slice(0, 4).join(" ")}</p>}
        {platform !== "youtube" && <p className="pu-music"><Music2 />Originalus garsas · {name}</p>}
      </div>
      <nav className="pu-nav">
        {NAV[platform].map(([I, label, kind], k) => (
          <span key={k} className={kind === "create" ? "create" : ""}><I />{label && <small>{label}</small>}</span>
        ))}
      </nav>
    </div>
  );
}

// Laikinas sluoksnis: saugi zona (žalia), galimas persidengimas (geltona – zonos), aptiktas persidengimas (raudona)
function inter(a, b) {
  const x = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
  const y = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  return (x * y) / Math.max(1e-6, a.w * a.h);
}
export function safeRect(zones) {
  let top = 0, bottom = 1, left = 0, right = 1;
  for (const z of zones) {
    if (z.w > 0.9 && z.y < 0.2) top = Math.max(top, z.y + z.h);
    else if (z.w > 0.7 && z.y > 0.6) bottom = Math.min(bottom, z.y);
    else if (z.x > 0.7) right = Math.min(right, z.x);
    else if (z.x < 0.1 && z.w < 0.1) left = Math.max(left, z.x + z.w);
  }
  return { x: left, y: top, w: right - left, h: bottom - top };
}
export function ZonesLayer({ zones, boxes }) {
  const safe = safeRect(zones);
  return (
    <svg className="zones" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden>
      {zones.map((z, k) => (
        <rect key={k} className={"z-" + z.level} x={z.x * 100} y={z.y * 100} width={z.w * 100} height={z.h * 100} />
      ))}
      <rect className="z-safe" x={safe.x * 100} y={safe.y * 100} width={safe.w * 100} height={safe.h * 100} />
      {(boxes || []).map((b, k) => {
        const hit = zones.some(z => inter(b, z) > (b.kind === "face" ? 0.15 : 0.25));
        return <rect key={"b" + k} className={"b " + (hit ? "b-hit" : "b-ok")} x={b.x * 100} y={b.y * 100} width={b.w * 100} height={b.h * 100} />;
      })}
    </svg>
  );
}

// Telefono rėmas: ekranas 9:16 (video ar paveikslėlis), sąsaja ir zonos ant viršaus
export const Phone = forwardRef(function Phone({ children, platform, label, small, className = "" }, ref) {
  return (
    <figure className={"vphone" + (small ? " small" : "") + " " + className} data-platform={platform} ref={ref}>
      <div className="vscreen">{children}</div>
      {label && <figcaption>{label}</figcaption>}
    </figure>
  );
});
