"""🎨 Studijos stiliaus pagrindas (0 sluoksnis): akcentų spalvos ir teksto pozicijos.

Naudoja ir efektai (accents), ir galutinis video (reels_studio) – todėl čia, o ne aukštesniame sluoksnyje.
"""
import re

# Akcento spalvos: pavadinimas -> (RGB hex, teksto spalva ant jos)
ACCENTS = {
    "Gintaro gradientas": ("E9A23B", "071326"),
    "Aukso gradientas": ("D9B24C", "0B0B0C"),
    "Sidabro gradientas": ("C9CBD1", "0B0B0C"),
    "Auksas": ("E3C16F", "0B0B0C"),
    "Šampanas": ("F1E3C6", "0B0B0C"),
    "Balta": ("FFFFFF", "000000"),
    "Geltona": ("FFD60A", "000000"),
    "Raudona": ("FF3B30", "FFFFFF"),
    "Mėlyna": ("0A84FF", "FFFFFF"),
    "Rožinė": ("FF2D92", "FFFFFF"),
    "Oranžinė": ("FF8A1F", "0B0B0C"),
    "Neono žydra": ("22D3EE", "0B0B0C"),
}



def accent_colors(accent):
    """Akcento (RGB hex, teksto spalva ant jos). Prekės ženklo spalva perduodama kaip „#RRGGBB“."""
    if isinstance(accent, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", accent):
        rgb = accent[1:].upper()
        r, g, b = (int(rgb[i:i + 2], 16) for i in (0, 2, 4))
        return rgb, "0B0B0C" if 0.299 * r + 0.587 * g + 0.114 * b > 150 else "FFFFFF"
    return ACCENTS.get(accent, ACCENTS["Auksas"])


# Titrų ir kabliuko aukštis (kadro aukščio dalis)
SUBTITLE_POSITIONS = {"Viduryje": 0.62, "Žemiau": 0.72, "Apačioje": 0.78}
HOOK_POSITIONS = {"Viršuje": 0.12, "Aukščiau": 0.2, "Žemiau": 0.3}
