import html, json, os, re, unicodedata, urllib.parse, urllib.request, smtplib, time
from email.message import EmailMessage
from datetime import datetime, timezone, timedelta
from pathlib import Path

API = "https://www.uruguayconcursa.gub.uy/api-backend/llamados/find"
WEB = "https://www.uruguayconcursa.gub.uy/search?status=Abierto&announcementYear="
DEPTOS = ["Artigas", "Canelones", "Cerro Largo", "Colonia", "Durazno", "Flores", "Florida",
    "Lavalleja", "Maldonado", "Montevideo", "Paysandú", "Río Negro", "Rivera", "Rocha", "Salto",
    "San José", "Soriano", "Tacuarembó", "Treinta y Tres"]

def bajar(anio, pagina_n):
    filtros = {"PaginaActual": pagina_n, "CntPorPagina": 10, "ListaLlaEstWeb": ["Abierto"], "Anio": anio}
    pedido = urllib.request.Request(API, data=json.dumps({"llamadosFiltros": filtros}).encode(),
        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json",
                 "Content-Type": "application/json", "Referer": WEB + str(anio)})
    with urllib.request.urlopen(pedido, timeout=60) as r:
        return json.load(r)

def llamados():
    hoy = datetime.now(timezone(timedelta(hours=-3))).date()
    todos = {}
    for anio in (hoy.year, hoy.year - 1):
        n, paginas = 1, 1
        while n <= paginas:
            datos = bajar(anio, n)
            if "ListaLlamados" not in datos:
                print("Sin lista para", anio, "página", n, "respuesta:", str(datos)[:500])
                break
            paginas = int(datos["cntPaginas"])
            for x in datos["ListaLlamados"]:
                if not x["LlaFchCieIns"] or x["LlaFchCieIns"] >= hoy.isoformat():
                    todos[x["LlaId"]] = x
            n += 1
            time.sleep(1)
    return list(todos.values())

def normal(t):
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")

def contiene(texto, frase):
    return re.search(r"\b" + re.escape(normal(frase)) + r"\b", texto) is not None

def evaluar(texto, p):
    t = normal(texto)
    if any(contiene(t, x) for x in p["excluir_si_pide"]):
        return 0, []
    nombrados = [d for d in DEPTOS if contiene(t, d)]
    if p["departamentos"] and nombrados and not any(contiene(t, d) for d in p["departamentos"]):
        return 0, []
    hallado = [k for k in p["palabras_clave"] if contiene(t, k)]
    return sum(p["palabras_clave"][k] for k in hallado), hallado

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
    items = llamados()
    if not items:
        raise SystemExit("No llegaron llamados: no actualizo nada")
    archivo = Path("vistos.json")
    vistos = set(json.loads(archivo.read_text())) if archivo.exists() else set()
    lista = []
    for i in items:
        campos = ["LlaTit", "Inciso", "UnidadEjecutora", "LlaLugDes", "TipTarDsc"]
        puntos, hallado = evaluar(" ".join(i.get(c) or "" for c in campos), p)
        link = f'https://www.uruguayconcursa.gub.uy/llamado/{i["LlaId"]}'
        titulo = f'{i["LlaTit"]} (N.º {i["LlaNum"]}, {i["Inciso"]}, cierra {i["LlaFchCieIns"]})'
        if puntos >= p["puntaje_minimo"]:
            lista.append(dict(titulo=titulo, link=link, puntos=puntos, hallado=hallado, nuevo=i["LlaId"] not in {re.split(r"[#/]", v)[-1] for v in vistos}))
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
