"""🏗 Architektūros taisyklės (CLAUDE.md → „Architektūra“): sluoksniai, failų dydis, pasikartojantis kodas (DRY).

Sluoksnis gali importuoti tik žemesnius (ar savo) sluoksnius. Aukštesnio sluoksnio importas žemesniame = klaida.
Naujas modulis turi būti įrašytas į LAYERS – kitaip testas nepraeis (sąmoningas sprendimas, kur jis priklauso).
"""
import ast
import collections
import glob
import hashlib
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 0 – pagrindas (ffmpeg, tekstai), 1 – efektai ir analizė, 2 – galutinis video, 3 – darbų eiga,
# 4 – sąsajos (HTTP API, Streamlit). Žemesni sluoksniai nežino apie aukštesnius ir apie žiniatinklio karkasus.
LAYERS = {
    "video_editor": 0, "scripts": 0, "style": 0, "geom": 0, "frame_io": 0,
    "animations": 1, "accents": 1, "aim": 1, "vidiq": 1, "bgswap": 1, "analyzer": 1, "logos": 1, "aitheme": 1, "screenfx": 1, "officefx": 1, "splitbg": 1, "fxpack": 1, "automontage": 1,
    "studio_memory": 1, "longform": 1, "preflight": 1,
    "viewer_zones": 1, "viewer_scan": 1, "viewer_report": 1, "viewer_ai": 1, "autofix": 1, "context_check": 1,
    "cost_estimate": 1,
    "reels_studio": 2,
    "engine": 3,
    "accounts": 4, "split_routes": 4, "analysis_routes": 4, "director_fx": 4, "cover_routes": 4, "vidiq_routes": 4, "voice_routes": 4, "features": 4, "memory_routes": 4, "longform_routes": 4, "preflight_routes": 4, "viewer_routes": 4, "autofix_routes": 4, "rescue_routes": 4, "job_store": 4, "project_history": 4, "spend_ledger": 4, "uploads": 4, "project_store": 4, "clips_ui": 4, "main": 4, "server": 4, "pages": 4,
    "make_music": 0, "make_backgrounds": 0,
}
FRAMEWORKS = {"streamlit", "fastapi", "starlette", "uvicorn"}
FRAMEWORK_FREE_UP_TO = 3  # 0–3 sluoksniai – be žiniatinklio karkasų (juos galima naudoti ir be serverio)

# Žinoma techninė skola: leidžiama, bet NEDIDINTI. Sutvarkius – išbraukti.
KNOWN_DEBT = {
    ("server", "clips_ui"),  # OpenAI rakto skaitymas – perkelti į atskirą modulį be Streamlit
}

# Failo eilučių riba: naujiems – 800; esamiems dideliems – dabartinis dydis + atsarga (nauja funkcija –
# į naują modulį, ne į jau per didelį failą).
MAX_LINES_NEW = 800
MAX_LINES = {"api/server.py": 3400, "reels_studio.py": 1900, "fxpack.py": 1900, "video_editor.py": 1500,
             "engine.py": 1350, "accents.py": 1100, "pages/1_Reels_studija.py": 2300}

MIN_DUP_LINES = 6  # tokio ilgio vienodos funkcijos dviejose vietose = pažeistas DRY


def py_files():
    fs = glob.glob(os.path.join(ROOT, "*.py")) + glob.glob(os.path.join(ROOT, "api", "*.py")) \
        + glob.glob(os.path.join(ROOT, "pages", "*.py")) + glob.glob(os.path.join(ROOT, "tools", "*.py"))
    return sorted(f for f in fs if not f.endswith("__init__.py"))


def mod_name(path):
    rel = os.path.relpath(path, ROOT)
    return "pages" if rel.startswith("pages") else os.path.splitext(os.path.basename(rel))[0]


def imports(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield a.name.split(".")[0]
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            yield n.module.split(".")[0]


def test_every_module_has_a_layer():
    missing = [mod_name(f) for f in py_files() if mod_name(f) not in LAYERS]
    assert not missing, f"Įrašykite naujus modulius į LAYERS (tests/test_architecture.py): {missing}"


def test_layers_only_import_downwards():
    bad = []
    for f in py_files():
        me = mod_name(f)
        for imp in set(imports(f)):
            if imp in LAYERS and imp != me and LAYERS[imp] > LAYERS[me] and (me, imp) not in KNOWN_DEBT:
                bad.append(f"{me} (sl. {LAYERS[me]}) → {imp} (sl. {LAYERS[imp]})")
            if imp in FRAMEWORKS and LAYERS[me] <= FRAMEWORK_FREE_UP_TO:
                bad.append(f"{me} (sl. {LAYERS[me]}) naudoja {imp}")
    assert not bad, "Sluoksnių pažeidimai:\n" + "\n".join(bad)


def test_no_import_cycles():
    graph = {mod_name(f): {i for i in imports(f) if i in LAYERS and i != mod_name(f)} for f in py_files()}
    state, cycle = {}, []

    def visit(n, path):
        state[n] = 1
        for m in graph.get(n, ()):
            if state.get(m) == 1:
                cycle.append(path + [m])
            elif not state.get(m):
                visit(m, path + [m])
        state[n] = 2
    for n in graph:
        if not state.get(n):
            visit(n, [n])
    assert not cycle, f"Importų ciklai: {cycle}"


def test_known_debt_still_exists():
    """Sutvarkytą skolą išbraukite iš KNOWN_DEBT, kad ji negrįžtų."""
    actual = {(mod_name(f), i) for f in py_files() for i in imports(f)}
    assert KNOWN_DEBT <= actual, f"Jau sutvarkyta – išbraukite: {KNOWN_DEBT - actual}"


def test_file_size_limits():
    over = []
    for f in py_files():
        rel = os.path.relpath(f, ROOT)
        n = sum(1 for _ in open(f, encoding="utf-8"))
        if n > MAX_LINES.get(rel, MAX_LINES_NEW):
            over.append(f"{rel}: {n} > {MAX_LINES.get(rel, MAX_LINES_NEW)}")
    assert not over, "Per dideli failai – iškelkite naują funkciją į atskirą modulį:\n" + "\n".join(over)


def test_no_duplicate_functions():
    seen = collections.defaultdict(list)
    for f in py_files():
        for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) or n.end_lineno - n.lineno < MIN_DUP_LINES:
                continue
            body = n.body[1:] if isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) \
                else n.body
            key = hashlib.sha1(ast.dump(ast.Module(body=body, type_ignores=[]), annotate_fields=False).encode())
            seen[key.hexdigest()].append(f"{os.path.relpath(f, ROOT)}:{n.lineno} {n.name}")
    dups = [v for v in seen.values() if len(v) > 1]
    assert not dups, "Vienodos funkcijos kelose vietose – palikite vieną (DRY):\n" + "\n".join(map(str, dups))
