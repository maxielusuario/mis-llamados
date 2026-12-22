import html, json, os, re, unicodedata, urllib.parse, urllib.request, smtplib
from email.message import EmailMessage
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path

FEED = "https://www.uruguayconcursa.gub.uy/Portal/servlet/com.si.recsel.arssllamados?,ABIERTO"

def bajar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(pedido, timeout=40) as r:
        return r.read()

def normal(t):
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")

def contiene(texto, frase):
    return re.search(r"\b" + re.escape(normal(frase)) + r"\b", texto) is not None

def evaluar(texto, p):
    t = normal(texto)
    if any(contiene(t, x) for x in p["excluir_si_pide"]):
        return 0, []
    if p["departamentos"] and not any(contiene(t, d) for d in p["departamentos"]):
        return 0, []
    hallado = [k for k in p["palabras_clave"] if contiene(t, k)]
    return sum(p["palabras_clave"][k] for k in hallado), hallado

def detalle(url):
    try:
        crudo = bajar(url).decode("utf-8", "replace")
        crudo = re.sub(r"(?s)<(script|style|select).*?</\1>", " ", crudo)
        return html.unescape(re.sub(r"<[^>]+>", " ", crudo))
    except Exception as e:
        print("No pude leer", url, e)
        return ""

def pagina(lista, total, resumen=""):
    ahora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    filas = "".join(
        f'<li data-n="{"1" if x["nuevo"] else "0"}"><b>{x["puntos"]}</b><div>'
        f'<a href="{html.escape(x["link"])}">{html.escape(x["titulo"])}</a>'
        f'<p>{"Nuevo. " if x["nuevo"] else ""}Coincide: {html.escape(", ".join(x["hallado"]))}</p></div></li>'
        for x in lista) or "<li>Ningún llamado coincide hoy. Probá sumar palabras o bajar el puntaje mínimo.</li>"
    return f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Mis llamados</title><style>
:root{{color-scheme:light dark;--f:light-dark(#f3f6fa,#101c2c);--t:light-dark(#14243a,#e6edf6);--a:light-dark(#1456a8,#8cc0ff);--s:light-dark(#f2b81b,#d9a514)}}
body{{background:var(--f);color:var(--t);font:17px/1.5 system-ui,sans-serif;max-width:44rem;margin:auto;padding:1rem}}
h1{{font-size:2.2rem;border-bottom:6px solid var(--s);margin-bottom:.5rem}}
input[type=search]{{width:100%;box-sizing:border-box;font:inherit;padding:.6rem}}
ul{{list-style:none;padding:0}}li{{display:flex;gap:1rem;padding:1rem 0;border-bottom:1px solid #8886}}
li b{{font-size:1.6rem;color:var(--a);min-width:2ch}}a{{color:var(--a);font-weight:600}}p{{margin:.2rem 0}}
</style><h1>Mis llamados</h1>
<p><strong>Mi perfil:</strong> {html.escape(resumen)}</p>
<p>{len(lista)} posibles de {total} abiertos. Actualizado {ahora}.</p>
<input type="search" id="q" placeholder="Buscar en los resultados" aria-label="Buscar">
<label><input type="checkbox" id="n"> Solo nuevos</label><ul>{filas}</ul>
<script>
function f(){{document.querySelectorAll('li').forEach(l=>l.style.display=
l.textContent.toLowerCase().includes(q.value.toLowerCase())&&(!n.checked||l.dataset.n=='1')?'':'none')}}
q.oninput=n.onchange=f
</script></html>"""

def avisar(texto):
    usuario, clave = os.getenv("CORREO"), os.getenv("CORREO_CLAVE")
    if not (usuario and clave):
        print("Correo sin configurar")
        return False
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = "Nuevos llamados para vos", usuario, usuario
    m.set_content(texto)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(usuario, clave)
        s.send_message(m)
    return True

def main():
    p = json.loads(Path("perfil.json").read_text(encoding="utf-8"))
    items = ET.fromstring(bajar(FEED)).findall(".//item")
    if not items:
        raise SystemExit("El RSS vino vacío: no actualizo nada")
    archivo = Path("vistos.json")
    vistos = set(json.loads(archivo.read_text())) if archivo.exists() else set()
    lista = []
    for i in items:
        titulo, link = i.findtext("title", "").strip(), i.findtext("link", "").strip()
        texto = f'{titulo} {i.findtext("description", "")} {detalle(link)}'
        puntos, hallado = evaluar(texto, p)
        if puntos >= p["puntaje_minimo"]:
            lista.append(dict(titulo=titulo, link=link, puntos=puntos, hallado=hallado, nuevo=link not in vistos))
    lista.sort(key=lambda x: (not x["nuevo"], -x["puntos"]))
    Path("docs").mkdir(exist_ok=True)
    Path("docs/index.html").write_text(pagina(lista, len(items), p.get("resumen", "")), encoding="utf-8")
    nuevos = [x for x in lista if x["nuevo"]]
    enviados = True
    for k in range(0, len(nuevos), 8):
        enviados = avisar("Nuevos llamados para vos:\n\n" + "\n\n".join(
            f'{x["titulo"]}\n{x["link"]}' for x in nuevos[k:k+8])) and enviados
    if enviados:
        archivo.write_text(json.dumps(sorted(vistos | {x["link"] for x in lista})))
    else:
        archivo.write_text(json.dumps(sorted(vistos)))
    print(len(items), "abiertos,", len(lista), "posibles,", len(nuevos), "nuevos")

if __name__ == "__main__":
    main()
