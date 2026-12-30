"""Generador estático Carrefour Hypermotion. Python 3, sin dependencias."""
from pathlib import Path
from string import Template
from html import escape
from datetime import date, datetime
from urllib.parse import urlsplit, quote, parse_qs
from collections import Counter
import json
import re
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "contenido"
NAV = {
    "index.html": "Inicio", "gazzetta-della-frutta.html": "Gazzetta della Frutta",
    "lore-hypermotion.html": "Equipos", "pasillo-de-las-galletas.html": "El Pasillo de las Galletas",
    "musica.html": "Música",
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
def rich(value):
    """Negritas editoriales **texto**, sin permitir HTML introducido por el CMS."""
    parts = re.split(r"\*\*([^*\n]+)\*\*", str(value if value is not None else ""))
    return "".join(f"<strong>{e(part)}</strong>" if i % 2 else e(part).replace(chr(10), "<br>") for i,part in enumerate(parts))
def paragraphs(values):
    return "\n".join(f"<p>{rich(p)}</p>" for p in values or [])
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
def youtube_id(value):
    """Admite los formatos habituales de enlaces de YouTube, sin HTML arbitrario."""
    parsed = urlsplit(str(value or "").strip())
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError(f"Enlace HTTPS de YouTube no válido: {value}")
    host = parsed.netloc.lower()
    parts = parsed.path.strip("/").split("/")
    if host == "youtu.be" and len(parts) == 1:
        video = parts[0]
    elif host in ("youtube.com", "www.youtube.com", "m.youtube.com") and parsed.path == "/watch":
        video = parse_qs(parsed.query).get("v", [""])[0]
    elif host in ("youtube.com", "www.youtube.com", "m.youtube.com", "www.youtube-nocookie.com") and len(parts) == 2 and parts[0] in ("embed", "shorts", "live"):
        video = parts[1]
    else:
        video = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
        raise ValueError(f"Identificador de vídeo de YouTube no válido: {value}")
    return video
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
    # La Taça conserva el orden oficial I, II, … aunque falte el periodo.
    if t["competicion"] == "taca-da-carrefour":
        return (0, 0, n or 999999, (t.get("orden_competicion") or 999999), t["titulo"])
    return (y, season, n, (t.get("orden_competicion") or 999999), t["titulo"])

def reference(value):
    # Pages CMS guarda {path}; también se aceptan identificadores antiguos.
    v = str(value or "").lstrip("/")
    if v.startswith("contenido/clubes/") and v.endswith(".json"):
        return Path(v).stem
    return v

def build(out):
    inicio, equipos, reglamento = (load(x+".json") for x in ("inicio", "equipos", "reglamento"))
    all_clubs = collection("clubes")
    # Los clubes históricos tienen una referencia de campeón, pero no ficha pública.
    clubs = {slug:c for slug,c in all_clubs.items() if not c.get("solo_palmares")}
    for slug,c in clubs.items():
        if c.get("temporadas") is None:
            raise ValueError(f"Faltan las temporadas del club activo: {slug}")
    trophies = list(collection("trofeos").values())
    editions = collection("ediciones")
    pasillo, musica = load("pasillo.json"), load("musica.json")
    debates = collection("tertulia")
    if pasillo.get("titulo"):
        NAV["pasillo-de-las-galletas.html"] = pasillo["titulo"]
    for slug,d in debates.items():
        date.fromisoformat(d["fecha"])
        d["club_a"],d["club_b"] = reference(d.get("club_a","")),reference(d.get("club_b",""))
        a,b = d["club_a"],d["club_b"]
        if a or b:
            if a not in clubs or b not in clubs or a == b:
                raise ValueError(f"Debate {slug}: selecciona dos clubes distintos, o deja ambos vacíos.")
        if not all(d.get(k) for k in ("titulo","categoria","autor","resumen","cuerpo")):
            raise ValueError(f"Faltan datos del debate {slug}.")
    featured_debates = sorted(debates.items(),key=lambda x:(x[1]["fecha"],x[0]),reverse=True)
    temas = musica.get("temas") or []
    for tema in temas:
        tema["video_id"] = youtube_id(tema["youtube"])
    categories = sorted(load("competiciones.json"), key=lambda x:x["orden"])
    cats = {c["id"]:c for c in categories}
    if len(cats)!=len(categories): raise ValueError("Identificadores de competición duplicados")
    for t in trophies:
        t["club"] = reference(t["club"])
        if t["club"] not in all_clubs or t["competicion"] not in cats:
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
        c=all_clubs[slug]
        if c.get("solo_palmares"):
            return f'<span class="club-historico">{picture(c["escudo"], "", prefix, "loading=lazy")}<span>{e(clubname(c, field))}<small>Club extinto</small></span></span>'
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

    def matchup(d, prefix="", with_names=True):
        if not d or not d.get("club_a"):
            return ""
        left,right=clubs[d["club_a"]],clubs[d["club_b"]]
        def crest(c):
            name=clubname(c,"nombre_catalogo")
            name_html=f'<span>{e(name)}</span>' if with_names else ""
            return f'<div class="escudo-debate">{picture(c["escudo"],"Escudo de "+name,prefix)}{name_html}</div>'
        return f'<div class="duelo-escudos">{crest(left)}<span class="duelo-vs">VS</span>{crest(right)}</div>'
    def debate_visual(d, prefix="", with_names=True):
        if d and d.get("imagen"):
            return picture(d["imagen"],d.get("alt") or d["titulo"],prefix)
        return matchup(d,prefix,with_names) or f'<div class="duelo-sin-imagen">{e(pasillo["titulo"])}</div>'
    accesses=[]
    classes = {"gazzetta-della-frutta.html":"gazzetta","lore-hypermotion.html":"equipos","pasillo-de-las-galletas.html":"tertulia"}
    for a in inicio["accesos"]:
        dest=a["destino"]
        if dest=="pasillo-de-la-discordia.html": dest="pasillo-de-las-galletas.html"
        if dest not in classes: raise ValueError("Destino de inicio no válido: "+dest)
        kind=classes[dest]
        visual=picture(a["imagen"],a.get("alt") or a["titulo"]) if a.get("imagen") else debate_visual(featured_debates[0][1] if featured_debates else None,with_names=False) if kind=="tertulia" else picture(None,"")
        accesses.append(f'<a class="acceso{" acceso-equipos" if kind=="equipos" else ""}" href="{dest}"><div class="acceso-imagen imagen-{kind}">{visual}</div><div class="acceso-texto"><h2>{e(a["titulo"])}</h2><p>{rich(a["descripcion"])}</p><span class="acceso-enlace">{e(a["enlace"])} <span aria-hidden="true">→</span></span></div></a>')
    write("index.html","Inicio","index.html",template("inicio", titulo=e(inicio["titulo"]).replace("\n","<br>"), subtitulo=e(inicio["subtitulo"]), parrafos=paragraphs(inicio["parrafos"]), accesos="\n".join(accesses), artista=e(musica["artista"])))
    cards=[]
    for i,(slug,c) in enumerate(sorted(clubs.items(), key=lambda p:(p[1].get("orden",9999),p[1]["nombre"]))):
        name=clubname(c,"nombre_catalogo")
        color=c.get("color") or "#00336b"
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color): raise ValueError(f"Color no válido en {slug}: {color}")
        rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
        lum=sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x,w in zip(rgb,(.2126,.7152,.0722)))
        fg="#0a111c" if (lum+.05)/.055>1.05/(lum+.05) else "#ffffff"
        cards.append(f'<a class="tarjeta club-tarjeta" href="clubes/{slug}.html" aria-labelledby="nombre-{slug}" style="--color-club:{color};--texto-club:{fg}"><div class="club-imagen">{picture(c["escudo"],"Escudo de "+name,attrs="fetchpriority=high" if i<2 else "loading=lazy")}</div><div class="club-descripcion"><h2 id="nombre-{slug}">{e(name)}</h2><p>{rich(c["descripcion"])}</p></div></a>')
        ts=[t for t in trophies if t["club"]==slug]
        counts=Counter(t["competicion"] for t in ts if t.get("contabilizar",True) is not False)
        stats=list(c.get("contadores_historicos") or [{"nombre":cat["nombre"],"competiciones":[cat["id"]],"anteriores":0} for cat in categories])
        used={cat for stat in stats for cat in stat["competiciones"]}
        # Internacional PRICA se muestra siempre, incluso si el club no ha ganado ninguna.
        # Se conserva la ordenación y agrupación histórica de los demás marcadores.
        if "internacional-prica" not in used:
            pos=next((i for i,stat in enumerate(stats) if {"champions-league-prica","conference-prica"}.intersection(stat["competiciones"])),len(stats))
            stats.insert(pos,{"nombre":cats["internacional-prica"]["nombre"],"competiciones":["internacional-prica"],"anteriores":0})
            used.add("internacional-prica")
        stats=stats+[{"nombre":cat["nombre"],"competiciones":[cat["id"]],"anteriores":0} for cat in categories if cat["id"] not in used and counts[cat["id"]]]
        counters="\n".join(f'<div class="contador-trofeo"><dt>{e(stat["nombre"])}</dt><dd>{int(stat.get("anteriores",0))+sum(counts[k] for k in stat["competiciones"])}</dd></div>' for stat in stats)
        detail="".join(f'<article class="dato-club"><span class="numero-dato">{i:02}</span><div><h3>{e(d["titulo"])}</h3><p>{rich(d["texto"])}</p></div></article>' for i,d in enumerate((c.get("datos") or []),1))
        detail=f'<h2 class="titulo-datos">{e(c.get("titulo_datos") or "Datos del club")}</h2><div class="rejilla-datos">{detail}</div>' if detail else ""
        relation_groups=[]
        for kind,label in [("rival","Rivalidades"),("vinculo","Vínculos")]:
            rs=[r for r in (c.get("relaciones") or []) if r["tipo"]==kind]
            if rs:
                rows="".join(f'<li>{club_link(r["equipo"],"../",True)}<span>{rich(r.get("descripcion",""))}</span></li>' for r in rs)
                relation_groups.append(f'<section class="grupo-relaciones {kind}"><h3>{label}</h3><ul class="relaciones-lista">{rows}</ul></section>')
        relations='<section class="tarjeta panel seccion-club"><h2>Relaciones entre clubes</h2><div class="relaciones-grid">'+"".join(relation_groups)+'</div></section>' if relation_groups else ""
        # Club rooms group the North/South conferences (and their cups) by age.
        def club_group(t):
            order=cats[t["competicion"]]["orden"]
            return {3:2, 5:4}.get(order,order)
        ts.sort(key=lambda t:(club_group(t), *history_order(t)))
        write("clubes/"+slug+".html",c["nombre"],"lore-hypermotion.html", template("club",nombre=e(c["nombre"]),escudo=picture(c["escudo"],"Escudo de "+c["nombre"],"../"), temporadas=e(c["temporadas"]),historia=paragraphs(c.get("historia",[])), datos=detail,fuente=link_external(c.get("fuente"),"Consultar ficha original ↗"),relaciones=relations,contadores=counters,vitrina=grid(ts,"../"),notas="".join(f'<p class="nota">{e(n)}</p>' for n in (c.get("notas_trofeos") or []))))
    write("lore-hypermotion.html","Lore Hypermotion","lore-hypermotion.html",template("equipos", titulo=e(equipos["titulo"]),intro=rich(equipos["introduccion"]),clubes="\n".join(cards)))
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
    debate_cards=[]
    for slug,d in featured_debates:
        fecha=e(date_label(d))
        visual=debate_visual(d)
        debate_cards.append(f'<article class="tarjeta noticia debate"><div class="debate-visual">{visual}</div><div class="tarjeta-contenido"><p class="subtitulo">{e(d["categoria"])} · {fecha}</p><h2>{e(d["titulo"])}</h2><p>{rich(d["resumen"])}</p><a class="boton" href="debates/{slug}.html">Leer debate →</a></div></article>')
        clubes_links=""
        if d["club_a"]:
            clubes_links='<div class="equipos-debate">'+club_link(d["club_a"],"../")+club_link(d["club_b"],"../")+'</div>'
        write("debates/"+slug+".html",d["titulo"],"pasillo-de-las-galletas.html",template("debate",titulo=e(d["titulo"]),seccion=e(pasillo["titulo"]),categoria=e(d["categoria"]),autor=e(d["autor"]),fecha=fecha,visual=debate_visual(d,"../"),resumen=rich(d["resumen"]),cuerpo=paragraphs(d["cuerpo"]),clubes=clubes_links,fuente=link_external(d.get("fuente"),"Consultar fuente ↗","boton")))
    write("pasillo-de-las-galletas.html",pasillo["titulo"],"pasillo-de-las-galletas.html",template("pasillo",titulo=e(pasillo["titulo"]),introduccion=rich(pasillo["introduccion"]),norma=rich(pasillo["norma"]),debates="\n".join(debate_cards) or '<p>Próximamente, nuevos debates.</p>'))
    # Mantener enlaces históricos sin publicar los antiguos rumores en la sección nueva.
    for old_page in ("la-ley-rumana.html", "pasillo-de-la-discordia.html"):
        (out/old_page).write_text(template("redireccion", destino="pasillo-de-las-galletas.html", titulo=e(pasillo["titulo"])),encoding="utf-8")
    for slug in collection("rumores"):
        target=out/"noticias"/(slug+".html")
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(template("redireccion",destino="../pasillo-de-las-galletas.html",titulo=e(pasillo["titulo"])),encoding="utf-8")
    def song_card(tema, latest=False):
        vid=tema["video_id"]
        title=tema.get("titulo") or ("Último Tema" if latest else "Tema de "+musica["artista"])
        description=f'<p>{rich(tema["descripcion"])}</p>' if tema.get("descripcion") else ""
        player=(f'<div class="video-musica"><iframe src="https://www.youtube.com/embed/{vid}" title="{e(title)} — {e(musica["artista"])}" '
                'loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
                'referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div>')
        heading=f'<h3>{e(title)}</h3>' if title!="Último Tema" else ""
        button=link_external("https://www.youtube.com/watch?v="+vid,"Ver en YouTube ↗","boton")
        return f'<article class="tarjeta panel tema-musical">{heading}{player}{description}<div class="acciones-musica">{button}</div></article>'
    latest=('<section class="ultimo-tema" aria-labelledby="ultimo-tema"><h2 id="ultimo-tema">Último Tema</h2>'+song_card(temas[0],True)+'</section>') if temas else '<p>Próximamente, nuevos temas.</p>'
    archive=('<section class="archivo-musica"><h2>Más temas</h2><div class="rejilla-temas">'+ "".join(song_card(t) for t in temas[1:])+'</div></section>') if len(temas)>1 else ""
    pack = musica.get("spicy_pack") or {}
    spicy = ""
    if pack.get("activo"):
        release = datetime.fromisoformat(pack["fecha"])
        if release.utcoffset() is None:
            raise ValueError("La fecha de Spicy Pack debe indicar el huso horario.")
        path = asset(pack["imagen"])
        covers = "".join(
            f'<li class="spicy-caratula" aria-label="Tema {i}: bloqueado"><img src="{path}" alt="" loading="lazy"><span class="spicy-candado" aria-hidden="true"></span></li>'
            for i in range(1,9)
        )
        spicy = template("spicy-pack", titulo=e(pack.get("titulo") or "Spicy Pack"),
                         fecha=e(release.isoformat()), fecha_texto=e(release.strftime("%d/%m/%Y")),
                         caratulas=covers, script=asset("/assets/musica/spicy-pack.js"))
    write("musica.html","Música","musica.html",template("musica",artista=e(musica["artista"]),presentacion=paragraphs(musica["presentacion"]),ultimo=latest,spicy=spicy,archivo=archive))
    pdf=asset(reglamento["pdf"])
    blocks="".join(f'<li><a href="{pdf}#page={int(b["pagina_pdf"])}" target="_blank" rel="noopener noreferrer"><span class="bloque-reglamento">{e(b["numero"])}</span><span class="nombre-bloque">{e(b["titulo"])}</span><span class="pagina-reglamento">Pág. {e(b["pagina_impresa"])} ↗</span></a></li>' for b in reglamento["bloques"])
    write("reglamento.html",reglamento["titulo"],"reglamento.html",template("reglamento",titulo=e(reglamento["titulo"]),introduccion=rich(reglamento["introduccion"]),documento=e(reglamento["titulo_documento"]),portada=asset(reglamento["portada"]),pdf=pdf,paginas=e(reglamento["paginas"]),bloques=blocks))
    shutil.copytree(ROOT/"assets",out/"assets")
    shutil.copy2(ROOT/"styles.css",out/"styles.css")
    (out/".nojekyll").touch()
    print(f"Generados {len(list(out.rglob('*.html')))} HTML, {len(clubs)} clubes, {len(trophies)} títulos, {len(editions)} ediciones y {len(debates)} debates y {len(temas)} temas musicales.")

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
