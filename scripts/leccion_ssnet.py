"""Respaldo de los temas del día (orden del Fundador, 27-nov-2026): si el índice
investigacion/leccion_<año>T<n>.json tiene días sin verificar ("dia": null) en los próximos 10 días, los toma de
ssnet.org (texto oficial de la Guía de Estudio de la Biblia para adultos, en inglés) y guarda la traducción al
español en "dia" + el original en "dia_en" y "fuente_dia". Nunca pisa un día ya verificado (la fuente en español,
escuelasabaticamaestros.com, manda cuando llega primero). Solo títulos; nunca el texto de la lección.
Uso: python scripts/leccion_ssnet.py [--probar]
"""
import html
import json
import re
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MESES = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                     "September", "October", "November", "December"], 1)}
DIAS = "Sunday|Monday|Tuesday|Wednesday|Thursday|Friday"


def bajar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (canales-agent)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def texto(htm):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", htm)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|h\d|li|tr|td|table|section)>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    return "\n".join(re.sub(r"[ \t ]+", " ", x).strip() for x in t.splitlines())


def parsear(htm, anio):
    """{fecha: titulo_en} de domingo a viernes."""
    t = texto(htm)
    out = {}
    pat = rf"\b({DIAS})\b[^\n]*?\b({'|'.join(MESES)})\s+(\d{{1,2}})\s*\n+\s*([^\n]{{3,120}})"
    for _, mes, dia, tit in re.findall(pat, t):
        m = MESES[mes]
        try:
            f = date(anio, m, int(dia))
        except ValueError:
            continue
        out[str(f)] = tit.strip(" #*")
    return out


def traducir(txt, lang="es"):
    from deep_translator import GoogleTranslator
    return GoogleTranslator(source="en", target=lang).translate(txt).strip()


def trimestre_de(f):
    """Trimestre al que pertenece la lección de la fecha f (la lección 1 empieza el último sábado del trimestre
    anterior, así que cuenta el viernes en que termina esa semana de lección)."""
    d = date.fromisoformat(f)
    viernes = d + timedelta(days=(4 - d.weekday()) % 7)
    return viernes.year, (viernes.month - 1) // 3 + 1


def urls(anio, q, n):
    base = f"https://ssnet.org/lessons/{str(anio)[2:]}{'abcd'[q - 1]}/"
    pre = f"{str(anio)[2:]}{'abcd'[q - 1]}"
    return [f"{base}{pre}less{n:02d}.html", f"{base}less{n:02d}.html"]  # 2027: 27a/27aless02.html; antes: lessNN.html


def main():
    hoy = date.today()
    # Todos los índices: una lección 1 que empieza en diciembre vive en el índice del trimestre anterior.
    indices = {p: json.loads(p.read_text()) for p in sorted((ROOT / "investigacion").glob("leccion_*.json"))}
    if not indices:
        print("sin índice")
        return
    faltan = sorted((p, f) for p, idx in indices.items() for f, v in idx["fechas"].items()
                    if not v.get("dia") and str(hoy) <= f <= str(hoy + timedelta(days=10)))
    if not faltan:
        print("OK: no faltan temas en los próximos 10 días")
        return
    grupos = {}
    for p, f in faltan:
        n = indices[p]["fechas"][f]["leccion"]
        grupos.setdefault((trimestre_de(f), n), []).append((p, f))
    cambios = set()
    for ((anio, q), n), items in sorted(grupos.items()):
        dias, url = None, None
        for u in urls(anio, q, n):
            try:
                dias = parsear(bajar(u), anio)
            except Exception as ex:
                print("no se pudo leer", u, str(ex)[:100])
                continue
            if dias:
                url = u
                break
        if not dias:
            continue
        print(f"lección {n} ({anio}T{q}): {len(dias)} días en {url}")
        for p, f in items:
            en = dias.get(f)
            v = indices[p]["fechas"][f]
            if not en or v.get("dia") or "--probar" in sys.argv:
                continue
            try:
                es = traducir(en)
            except Exception as ex:
                print("  traducción falló:", str(ex)[:80])
                continue
            v.update(dia=es, dia_en=en, fuente_dia=f"{url} (título oficial en inglés, traducido)")
            if url not in indices[p].setdefault("fuentes", []):
                indices[p]["fuentes"].append(url)
            cambios.add(p)
            print(f"+ {f} · {es}")
    if "--probar" not in sys.argv:
        for p in cambios:
            p.write_text(json.dumps(indices[p], ensure_ascii=False, indent=1))
    print(f"OK: {len(cambios)} índice(s) actualizados desde ssnet.org")


if __name__ == "__main__":
    main()
