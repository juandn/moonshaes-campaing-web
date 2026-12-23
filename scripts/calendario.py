#!/usr/bin/env python3
"""Genera content/calendario/ (calendario de Harptos) a partir del campo `dia`
de cada nota de content/sesiones/ y del día actual de calendario.yaml."""
import re, shutil, unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CONTENT = RAIZ / "content"
SALIDA = CONTENT / "calendario"
MESES = [("Hammer", "Deepwinter"), ("Alturiak", "The Claw of Winter"),
         ("Ches", "The Claw of the Sunsets"), ("Tarsakh", "The Claw of Storms"),
         ("Mirtul", "The Melting"), ("Kythorn", "The Time of Flowers"),
         ("Flamerule", "Summertide"), ("Eleasis", "Highsun"),
         ("Eleint", "The Fading"), ("Marpenoth", "Leaf-Fall"),
         ("Uktar", "The Rotting"), ("Nightal", "The Drawing Down")]
# festival que sigue al mes (por nombre de mes)
FESTIVALES = {"Hammer": "Midwinter", "Tarsakh": "Greengrass", "Flamerule": "Midsummer",
              "Eleint": "Highharvestide", "Uktar": "Feast of the Moon"}


def norm(s):
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower().strip()


def cabecera(txt):
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(\n|$)", txt.lstrip("\ufeff"), re.S)
    datos = {}
    if m:
        for linea in m.group(1).splitlines():
            k = re.match(r"([A-Za-z_]\w*):[ \t]*(.*)$", linea)
            if k:
                datos[k.group(1)] = k.group(2).strip().strip("\"'")
    return datos


IDX = {norm(m): i for i, (m, _) in enumerate(MESES)}
FEST = {norm(f): f for f in FESTIVALES.values()} | {"shieldmeet": "Shieldmeet"}


def parse_dia(texto, anio_defecto):
    """'14 Mirtul 1501', '14 de Mirtul de 1501' o 'Midsummer 1501' -> (año, clave)."""
    t = [w for w in norm(texto).replace(",", " ").split() if w != "de"]
    anio = anio_defecto
    if t and t[-1].isdigit() and len(t[-1]) >= 3:
        anio = int(t.pop())
    if len(t) == 2 and t[0].isdigit() and t[1] in IDX and 1 <= int(t[0]) <= 30:
        return anio, ("m", IDX[t[1]], int(t[0]))
    if " ".join(t) in FEST:
        return anio, ("f", FEST[" ".join(t)])
    return None


def cargar_hoy():
    f = RAIZ / "calendario.yaml"
    datos = cabecera("---\n" + f.read_text(encoding="utf-8") + "\n---") if f.exists() else {}
    return parse_dia(datos["dia_actual"], None) if "dia_actual" in datos else None


def cargar_sesiones(anio_hoy):
    por_anio = {}
    for p in sorted((CONTENT / "sesiones").rglob("*.md")):
        d = cabecera(p.read_text(encoding="utf-8"))
        if "dia" not in d or d.get("draft", "").lower() == "true":
            continue
        r = parse_dia(d["dia"], anio_hoy)
        if not r:
            print(f"AVISO: no entiendo la fecha '{d['dia']}' en {p.name}")
            continue
        ruta = p.relative_to(CONTENT).with_suffix("").as_posix()
        por_anio.setdefault(r[0], {}).setdefault(r[1], []).append((ruta, d.get("title", p.stem)))
    return por_anio


def pagina(anio, sesiones, hoy, otros):
    es_hoy_anio = hoy and hoy[0] == anio
    def festival(nombre):
        enlaces = " · ".join(f"[[{r}|{t}]]" for r, t in sesiones.get(("f", nombre), []))
        marca = " *(hoy)*" if es_hoy_anio and hoy[1] == ("f", nombre) else ""
        return f'<div class="festival">\n\n**{nombre}**{marca}' + (f" — {enlaces}" if enlaces else "") + "\n\n</div>\n"
    def celda(i, n):
        s = sesiones.get(("m", i, n), [])
        txt = str(n)
        if s:
            txt = f"[[{s[0][0]}\\|{n}]]" + "".join(f"[[{r}\\|²]]" for r, _ in s[1:2])
        if es_hoy_anio and hoy[1] == ("m", i, n):
            txt = f"**{txt}**"
        return txt
    out = ["---", "title: Calendario de Harptos" if es_hoy_anio else f"title: Calendario {anio} DR", "---",
           f"**Año {anio} DR**" + (f" · Hoy: {hoy[1][2]} de {MESES[hoy[1][1]][0]}" if es_hoy_anio and hoy[1][0] == "m"
                                  else (f" · Hoy: {hoy[1][1]}" if es_hoy_anio else ""))]
    if otros:
        out.append("Otros años: " + " · ".join(f"[[calendario/{a}|{a}]]" for a in otros))
    out += ["", '<div class="harptos">', ""]
    for i, (mes, apodo) in enumerate(MESES):
        actual = " actual" if es_hoy_anio and hoy[1][0] == "m" and hoy[1][1] == i else ""
        out += [f'<div class="mes{actual}">', "", f"### {mes}", f"*{apodo}*", "", "| | | | | | | | | | |", "|" + "---|" * 10]
        for fila in range(3):
            out.append("| " + " | ".join(celda(i, fila * 10 + c + 1) for c in range(10)) + " |")
        out += ["", "</div>", ""]
        if mes in FESTIVALES:
            out += [festival(FESTIVALES[mes])]
            if mes == "Flamerule" and anio % 4 == 0:
                out += [festival("Shieldmeet")]
    out += ["</div>", ""]
    return "\n".join(out)


def main():
    hoy = cargar_hoy()
    anio_hoy = hoy[0] if hoy else None
    por_anio = cargar_sesiones(anio_hoy)
    anios = sorted(set(por_anio) | ({anio_hoy} if anio_hoy else set()))
    if not anios:
        print("Sin fechas: no se genera el calendario.")
        return
    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    SALIDA.mkdir(parents=True)
    principal = anio_hoy or anios[-1]
    for a in anios:
        otros = [x for x in anios if x != a]
        destino = SALIDA / ("index.md" if a == principal else f"{a}.md")
        txt = pagina(a, por_anio.get(a, {}), hoy if a == principal else None, otros if a == principal else [x for x in anios if x != a])
        if a != principal:
            txt = txt.replace("[[calendario/%d|%d]]" % (principal, principal), "[[calendario/index|%d]]" % principal)
        destino.write_text(txt, encoding="utf-8")
    print(f"Calendario generado: años {anios}")


main()
