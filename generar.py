"""Generador estático Carrefour Hypermotion. Python 3, sin dependencias."""
from pathlib import Path
from string import Template
from html import escape
from datetime import date
from urllib.parse import urlsplit, quote
from collections import Counter
import json
import re
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "contenido"
NAV = {
    "index.html": "Inicio", "gazzetta-della-frutta.html": "Gazzetta della Frutta",
    "lore-hypermotion.html": "Equipos", "la-ley-rumana.html": "La Ley Rumana",
    "competiciones.html": "Competiciones", "palmares.html": "Palmarés", "reglamento.html": "Reglamento"
}
def e(s): return escape(str(s if s is not None else ""), quote=True)
def load(name): return json.loads((DATA / name).read_text(encoding="utf-8"))
def collection(folder):
    result = {}
    for p in sorted((DATA / folder).glob("*.json")):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", p.stem):
            raise ValueError(f"Nombre de archivo no válido: {p.name}")
        result[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return result
def template(name, **values):
    return Template((ROOT / "plantillas" / (name + ".html")).read_text(encoding="utf-8")).substitute(values)
def paragraphs(values):
    return "\n".join(f"<p>{e(p).replace(chr(10), '<br>')}</p>" for p in values or [])
def asset(value, prefix=""):
    p = Path(str(value).lstrip("/"))
    if not value or not p.parts or p.parts[0] != "assets" or not (ROOT / p).is_file() or not (ROOT / p).resolve().is_relative_to((ROOT / "assets").resolve()):
        raise ValueError(f"Archivo multimedia no encontrado o no válido: {value}")
    return e(prefix + quote(p.as_posix(), safe="/"))
def external(value):
    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Enlace externo no válido: {value}")
    return e(value)
def link_external(url, label, cls="enlace-texto"):
    return f'<a class="{cls}" href="{external(url)}" target="_blank" rel="noopener noreferrer">{e(label)}</a>' if url else ""
def picture(value, alt, prefix="", attrs=""):
    return f'<img src="{asset(value, prefix)}" alt="{e(alt)}" {attrs}>' if value else '<span class="imagen-pendiente">Imagen pendiente</span>'
def small(text, cls=""):
    return f'<small class="{cls}">{e(text)}</small>' if text else ""
def sub(title, intro, button=""):
    return f'<section class="titulo-pagina"><h1>{e(title)}</h1><p>{e(intro)}</p>{button}</section>'
def main(body, cls="pagina-interior"):
    return f'<main class="contenedor {cls}">\n{body}\n</main>'
def date_label(r):
    if r.get("fecha_texto"): return r["fecha_texto"]
    d = date.fromisoformat(r["fecha"])
    return f"{d.day} de {('enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split())[d.month-1]} de {d.year}"
def history_order(t):
    # Existing order is retained within a category. New records have a period and
    # are inserted by year, then season; Roman editions break ties.
    period = t["periodo"].lower()
    year = re.search(r"\d{2,4}", period)
    y = int(year.group()) if year else 9999
    if y < 100: y += 2000
    season = 0 if "verano" in period else 1 if "invierno" in period else 2
    roman = re.match(r"^([IVXLCDM]+)\s", t["titulo"])
    n = 0
    if roman:
        vals = dict(I=1,V=5,X=10,L=50,C=100,D=500,M=1000)
        digits = [vals[c] for c in roman.group(1)]
        n = sum(-v if i+1<len(digits) and v<digits[i+1] else v for i,v in enumerate(digits))
    return (y, season, n, (t.get("orden_competicion") or 999999), t["titulo"])

def reference(value):
    # Pages CMS guarda {path}; también se aceptan identificadores antiguos.
    v = str(value).lstrip("/")
    if v.startswith("contenido/clubes/") and v.endswith(".json"):
        return Path(v).stem
    return v

def build(out):
    inicio, equipos, reglamento = (load(x+".json") for x in ("inicio", "equipos", "reglamento"))
    clubs = collection("clubes")
    trophies = list(collection("trofeos").values())
    editions = collection("ediciones")
    rumours = collection("rumores")
    categories = sorted(load("competiciones.json"), key=lambda x:x["orden"])
    cats = {c["id"]:c for c in categories}
    if len(cats)!=len(categories): raise ValueError("Identificadores de competición duplicados")
    for t in trophies:
        t["club"] = reference(t["club"])
        if t["club"] not in clubs or t["competicion"] not in cats:
            raise ValueError(f"Club o competición desconocida: {t['titulo']}")
        if not all(t.get(k) for k in ("titulo","periodo")): raise ValueError("Falta título o periodo")
    for slug,c in clubs.items():
        for r in (c.get("relaciones") or []):
            r["equipo"] = reference(r["equipo"])
            if r["equipo"] not in clubs or r["tipo"] not in ("rival","vinculo"):
                raise ValueError(f"Relación inválida: {slug}")
    def write(path, title, active, body):
        prefix = "../" if "/" in path else ""
        menu = "\n".join(f'<li><a href="{prefix}{page}"' + (' class="activo" aria-current="page"' if page==active else '') + f'>{e(label)}</a></li>' for page,label in NAV.items())
        html = template("base", titulo=e(title), prefijo=prefix, menu=menu, contenido=body)
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
    def clubname(c, field="nombre"):
        return c.get(field) or c["nombre"]
    def club_link(slug, prefix="", local=False, field="nombre"):
        c=clubs[slug]
        return f'<a href="{prefix if not local else ""}{"clubes/" if not local else ""}{slug}.html">{picture(c["escudo"], "", prefix, "loading=lazy")}{e(clubname(c, field))}</a>'
    def trophy_card(t, prefix="", show_club=False):
        note = t.get("nota_imagen" if show_club else "nota_ficha") or ""
        if show_club and not note: note = t.get("nota_imagen","")
        if not show_club and not note: note = t.get("nota_imagen","")
        winner = f'<div class="club-trofeo">{club_link(t["club"], field="nombre_palmares")}</div>' if show_club else ""
        return template("trofeo", imagen=picture(t.get("imagen"), t.get("alt_imagen") or "Trofeo " + t["titulo"], prefix,"loading=lazy"), titulo=e(t["titulo"]), periodo=e(t["periodo"]), nota=small(note,"imagen-provisional"), ganador=winner)
    def grid(ts, prefix="", show_club=False):
        if not ts: return '<p>Todavía no hay títulos registrados.</p>'
        return '<div class="rejilla-vitrina">' + "\n".join(trophy_card(t,prefix,show_club) for t in ts) + '</div>'

    accesses=[]
    classes = {"gazzetta-della-frutta.html":"gazzetta","lore-hypermotion.html":"equipos","la-ley-rumana.html":"rumores"}
    for a in inicio["accesos"]:
        dest=a["destino"]
        if dest not in classes: raise ValueError("Destino de inicio no válido: "+dest)
        kind=classes[dest]
        accesses.append(f'<a class="acceso{" acceso-equipos" if kind=="equipos" else ""}" href="{dest}"><div class="acceso-imagen imagen-{kind}">{picture(a["imagen"],a.get("alt") or a["titulo"])}</div><div class="acceso-texto"><h2>{e(a["titulo"])}</h2><p>{e(a["descripcion"])}</p><span class="acceso-enlace">{e(a["enlace"])} <span aria-hidden="true">→</span></span></div></a>')
    write("index.html","Inicio","index.html",template("inicio", titulo=e(inicio["titulo"]).replace("\n","<br>"), subtitulo=e(inicio["subtitulo"]), parrafos=paragraphs(inicio["parrafos"]), accesos="\n".join(accesses)))
    cards=[]
    for i,(slug,c) in enumerate(sorted(clubs.items(), key=lambda p:(p[1].get("orden",9999),p[1]["nombre"]))):
        name=clubname(c,"nombre_catalogo")
        color=c.get("color") or "#00336b"
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color): raise ValueError(f"Color no válido en {slug}: {color}")
        rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
        lum=sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x,w in zip(rgb,(.2126,.7152,.0722)))
        fg="#0a111c" if (lum+.05)/.055>1.05/(lum+.05) else "#ffffff"
        cards.append(f'<a class="tarjeta club-tarjeta" href="clubes/{slug}.html" aria-labelledby="nombre-{slug}" style="--color-club:{color};--texto-club:{fg}"><div class="club-imagen">{picture(c["escudo"],"Escudo de "+name,attrs="fetchpriority=high" if i<2 else "loading=lazy")}</div><div class="club-descripcion"><h2 id="nombre-{slug}">{e(name)}</h2><p>{e(c["descripcion"])}</p></div></a>')
        ts=[t for t in trophies if t["club"]==slug]
        counts=Counter(t["competicion"] for t in ts if t.get("contabilizar",True) is not False)
        stats=c.get("contadores_historicos") or [{"nombre":cat["nombre"].upper(),"competiciones":[cat["id"]],"anteriores":0} for cat in categories]
        used={cat for stat in stats for cat in stat["competiciones"]}
        stats=stats+[{"nombre":cat["nombre"].upper(),"competiciones":[cat["id"]],"anteriores":0} for cat in categories if cat["id"] not in used and counts[cat["id"]]]
        counters="\n".join(f'<div class="contador-trofeo"><dt>{e(stat["nombre"])}</dt><dd>{int(stat.get("anteriores",0))+sum(counts[k] for k in stat["competiciones"])}</dd></div>' for stat in stats)
        detail="".join(f'<article class="dato-club"><span class="numero-dato">{i:02}</span><div><h3>{e(d["titulo"])}</h3><p>{e(d["texto"])}</p></div></article>' for i,d in enumerate((c.get("datos") or []),1))
        detail=f'<h2 class="titulo-datos">{e(c.get("titulo_datos") or "Datos del club")}</h2><div class="rejilla-datos">{detail}</div>' if detail else ""
        relation_groups=[]
        for kind,label in [("rival","Rivalidades"),("vinculo","Vínculos")]:
            rs=[r for r in (c.get("relaciones") or []) if r["tipo"]==kind]
            if rs:
                rows="".join(f'<li>{club_link(r["equipo"],"../",True)}<span>{e(r.get("descripcion",""))}</span></li>' for r in rs)
                relation_groups.append(f'<section class="grupo-relaciones {kind}"><h3>{label}</h3><ul class="relaciones-lista">{rows}</ul></section>')
        relations='<section class="tarjeta panel seccion-club"><h2>Relaciones entre clubes</h2><div class="relaciones-grid">'+"".join(relation_groups)+'</div></section>' if relation_groups else ""
        # Club rooms group the North/South conferences (and their cups) by age.
        def club_group(t):
            order=cats[t["competicion"]]["orden"]
            return {3:2, 5:4}.get(order,order)
        ts.sort(key=lambda t:(club_group(t), *history_order(t)))
        write("clubes/"+slug+".html",c["nombre"],"lore-hypermotion.html", template("club",nombre=e(c["nombre"]),escudo=picture(c["escudo"],"Escudo de "+c["nombre"],"../"), temporadas=e(c["temporadas"]),historia=paragraphs(c.get("historia",[])), datos=detail,fuente=link_external(c.get("fuente"),"Consultar ficha original ↗"),relaciones=relations,contadores=counters,vitrina=grid(ts,"../"),notas="".join(f'<p class="nota">{e(n)}</p>' for n in (c.get("notas_trofeos") or []))))
    write("lore-hypermotion.html","Lore Hypermotion","lore-hypermotion.html",template("equipos", titulo=e(equipos["titulo"]),intro=e(equipos["introduccion"]),clubes="\n".join(cards)))
    index="".join(f'<li><a href="#{cat["id"]}">{e(cat["nombre"])}</a></li>' for cat in categories)
    groups=[]
    for cat in categories:
        ts=sorted([t for t in trophies if t["competicion"]==cat["id"]], key=history_order)
        groups.append(f'<section class="tarjeta panel grupo-competicion" id="{cat["id"]}"><div class="encabezado-competicion"><p class="subtitulo">{e(cat["tipo"])}</p><h2>{e(cat["nombre"])}</h2></div>{grid(ts,show_club=True)}</section>')
    write("competiciones.html","Competiciones","competiciones.html",template("competiciones",indice=index,grupos="\n".join(groups)))
    rows=[]
    for t in sorted(trophies,key=lambda t:((t.get("orden_palmares") or 999999), *history_order(t))):
        im=f'<img class="mini-trofeo" src="{asset(t["imagen"])}" alt="" loading="lazy">' if t.get("imagen") else ""
        rows.append(f'<tr><td><a class="titulo-tabla" href="competiciones.html#{t["competicion"]}">{im}{e(t["titulo"])}</a>{small(t.get("nota_palmares"))}</td><td>{club_link(t["club"],field="nombre_palmares")}</td><td>{e(t["periodo"])}</td></tr>')
    write("palmares.html","Palmarés","palmares.html",template("palmares",numero=len(trophies),filas="\n".join(rows)))
    edition_cards=[]
    for _,ed in sorted(editions.items(),key=lambda x:(x[1].get("orden",0),x[0]),reverse=True):
        pdf=asset(ed["pdf"]) if ed.get("pdf") else external(ed["pdf_url"]) if ed.get("pdf_url") else ""
        button=f'<a class="boton" href="{pdf}" target="_blank" rel="noopener noreferrer">Leer edición (PDF) ↗</a>' if pdf else '<p>PDF pendiente</p>'
        edition_cards.append(f'<article class="edicion tarjeta">{picture(ed["portada"],ed.get("alt") or "Portada de "+ed["titulo"])}<div class="tarjeta-contenido"><p class="subtitulo">{e(ed["temporada"])}</p><h2>{e(ed["titulo"])}</h2>{button}</div></article>')
    write("gazzetta-della-frutta.html","Gazzetta della Frutta","gazzetta-della-frutta.html",template("gazzetta",ediciones="\n".join(edition_cards)))
    rumour_cards=[]
    for slug,r in sorted(rumours.items(),key=lambda x:(x[1]["fecha"],x[0]),reverse=True):
        date.fromisoformat(r["fecha"])
        d=e(date_label(r))
        rumour_cards.append(f'<article class="tarjeta noticia">{picture(r["imagen"],r.get("alt") or r["titulo"])}<div class="tarjeta-contenido"><p class="subtitulo">{e(r["categoria"])} · {d}</p><h2>{e(r["titulo"])}</h2><p>{e(r["resumen"])}</p><a class="boton" href="noticias/{slug}.html">Leer artículo →</a></div></article>')
        write("noticias/"+slug+".html",r["titulo"],"la-ley-rumana.html",template("articulo",titulo=e(r["titulo"]),categoria=e(r["categoria"]),autor=e(r["autor"]),fecha=d,imagen=picture(r["imagen"],r.get("alt_articulo") or r["titulo"],"../"), resumen=e(r["resumen"]),cuerpo=paragraphs(r["cuerpo"]),fuente=link_external(r.get("fuente"),"Leer publicación original ↗","boton")))
    write("la-ley-rumana.html","La Ley Rumana","la-ley-rumana.html",template("rumores",noticias="\n".join(rumour_cards)))
    pdf=asset(reglamento["pdf"])
    blocks="".join(f'<li><a href="{pdf}#page={int(b["pagina_pdf"])}" target="_blank" rel="noopener noreferrer"><span class="bloque-reglamento">{e(b["numero"])}</span><span class="nombre-bloque">{e(b["titulo"])}</span><span class="pagina-reglamento">Pág. {e(b["pagina_impresa"])} ↗</span></a></li>' for b in reglamento["bloques"])
    write("reglamento.html",reglamento["titulo"],"reglamento.html",template("reglamento",titulo=e(reglamento["titulo"]),introduccion=e(reglamento["introduccion"]),documento=e(reglamento["titulo_documento"]),portada=asset(reglamento["portada"]),pdf=pdf,paginas=e(reglamento["paginas"]),bloques=blocks))
    shutil.copytree(ROOT/"assets",out/"assets")
    shutil.copy2(ROOT/"styles.css",out/"styles.css")
    (out/".nojekyll").touch()
    print(f"Generados {len(list(out.rglob('*.html')))} HTML, {len(clubs)} clubes, {len(trophies)} títulos, {len(editions)} ediciones y {len(rumours)} rumores.")

if __name__=="__main__":
    # No se modifica la versión publicada si la compilación falla.
    with tempfile.TemporaryDirectory(prefix=".compilar-",dir=ROOT) as temp:
        dest=Path(temp)/"web"
        dest.mkdir()
        build(dest)
        final=ROOT/"web"
        if final.exists(): shutil.rmtree(final)
        shutil.move(str(dest), str(final))
    print("Abre web/index.html para consultar el resultado.")
