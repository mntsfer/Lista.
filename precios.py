#!/usr/bin/env python3
"""Recolector de precios de santaisabel.cl para Lista Fácil.

Uso:
  python precios.py                       -> consulta todos los ingredientes y crea precios.json
  python precios.py --prueba "pollo"      -> prueba una sola búsqueda y guarda debug.html
"""
import json, random, re, sys, time, unicodedata
from datetime import date

import requests
from bs4 import BeautifulSoup

BASE = "https://www.santaisabel.cl"
CABECERAS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "es-CL,es;q=0.9",
}
PAUSA = (3, 6)  # segundos de espera entre consultas: sé amable con el sitio

# (id del ingrediente en la página, qué buscar, palabras de las que debe tener al menos una, palabras prohibidas)
# Todo en minúsculas y sin tildes.
BUSQUEDAS = [
    ("pollo", "pechuga de pollo", ["pechuga"], ["apanad", "nugget", "acaramel", "asada", "tirita", "crocante", "pate", "suprema", "pavo"]),
    ("pollo", "trutro de pollo", ["trutro", "tuto"], ["apanad", "nugget", "marinad"]),
    ("pollo", "pollo entero", ["pollo entero"], ["asado", "deli"]),
    ("carne", "carne molida vacuno", ["molida"], ["pollo", "pavo", "cerdo", "hamburguesa"]),
    ("res", "posta negra vacuno", ["posta", "lomo", "punta", "asiento", "sobrecostilla", "plateada"], ["hamburguesa"]),
    ("cerdo", "chuleta de cerdo", ["chuleta"], []),
    ("merluza", "merluza", ["merluza"], ["apanad", "hamburguesa"]),
    ("salmon", "salmon", ["salmon"], ["ahumad", "apanad", "hamburguesa", "nugget", "croqueta", "sashimi"]),
    ("atun", "atun", ["atun"], ["gato", "perro", "mascota"]),
    ("papa", "papas", ["papa"], ["frita", "prefrita", "pure", "snack", "chips", "bastones", "rustica"]),
    ("zanahoria", "zanahoria", ["zanahoria"], ["jugo", "snack"]),
    ("cebolla", "cebolla", ["cebolla"], ["frita", "snack", "polvo"]),
    ("tomate", "tomate", ["tomate"], ["salsa", "pasta", "pelado", "pure", "seco", "triturado", "ketchup", "jugo"]),
    ("zapallo", "zapallo", ["zapallo"], ["crema", "sopa", "italiano"]),
    ("zapallo", "zapallo camote", ["zapallo"], ["crema", "sopa", "italiano"]),
    ("choclo", "choclo", ["choclo"], ["crema", "snack", "lata", "conserva", "cremoso", "cocido"]),
    ("brocoli", "brocoli", ["brocoli"], ["crema", "sopa", "pizza"]),
    ("brocoli", "brócoli", ["brocoli"], ["crema", "sopa", "pizza"]),
    ("brocoli", "brocoli congelado", ["brocoli"], ["crema", "sopa", "pizza"]),
    ("espinaca", "espinaca", ["espinaca"], ["crema", "tallarin", "pasta", "fideo", "ravioli", "canelon", "pizza", "empanada", "sopa"]),
    ("pimenton", "pimenton", ["pimenton"], ["molido", "polvo", "salsa", "merken", "mix", "mermelada", "cracker", "crackelet", "galleta", "conserva", "frasco", "relleno", "asado"]),
    ("palta", "palta", ["palta"], ["pasta", "guacamole", "aceite"]),
    ("platano", "platano", ["platano"], ["chips", "snack", "harina", "deshidrat"]),
    ("arroz", "arroz grado 1", ["arroz"], ["preparado", "fideo", "galleta", "leche", "cereal", "integral", "crocante"]),
    ("fideos", "fideos espagueti", ["espagueti", "spaghetti", "tallarin", "fideo"], ["arroz", "sin gluten", "instantane"]),
    ("lentejas", "lentejas", ["lenteja"], ["sopa", "crema", "galleta", "lista", "listo", "drenad", "lata", "cocid", "conserva"]),
    ("porotos", "porotos", ["poroto"], ["negro", "verde", "lata", "conserva", "lista", "listo", "drenad", "cocid"]),
    ("negros", "porotos negros", ["negro"], ["arroz", "te ", "pimienta", "chocolate", "lata", "conserva", "lista", "listo", "drenad", "cocid", "aceituna", "gato"]),
    ("garbanzos", "garbanzos", ["garbanzo"], ["hummus", "snack", "lata", "lista", "listo", "drenad", "cocid", "conserva", "harina"]),
    ("avena", "avena", ["avena"], ["galleta", "barra", "leche", "bebida", "cereal"]),
    ("quinoa", "quinoa", ["quinoa"], ["galleta", "barra", "snack"]),
    ("pan", "pan de molde", ["pan de molde", "pan molde"], ["pita", "rallado", "hot dog", "hamburguesa"]),
    ("nueces", "nueces", ["nuez", "nueces"], ["mantequilla", "aceite", "bebida", "brownie", "galleta", "queque", "torta", "chocolate", "barra", "helado", "crema", "alfajor", "mix", "cereal"]),
    ("tofu", "tofu", ["tofu"], []),
    ("huevo", "huevos", ["huevo"], ["chocolate", "codorniz", "pascua", "tortilla", "kinder"]),
    ("leche", "leche entera", ["leche"], ["polvo", "condensada", "chocolate", "soya", "almendra", "avena", "coco", "descremada"]),
    ("queso", "queso gauda", ["queso"], ["crema", "untable", "rallado", "vegano"]),
    ("chorizo", "chorizo", ["chorizo"], ["vegano"]),
    ("limon", "limon", ["limon"], ["jugo", "limonada", "gel", "aroma"]),
    ("tortillas", "tortillas", ["tortilla"], ["papas", "chips", "snack", "nacho"]),
    ("hmaiz", "harina de maiz precocida", ["maiz"], []),
    ("harina", "harina de trigo", ["harina"], ["integral", "sin polvos", "maiz", "arroz"]),
    ("yogur", "yoghurt natural", ["natural"], ["griego", "bebible"]),
    ("manzana", "manzana", ["manzana"], ["jugo", "cocida", "deshidrat", "vinagre", "snack"]),
]


def n(texto):
    """Minúsculas y sin tildes, para comparar palabras."""
    return unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode().lower()


def num(texto):
    return int(texto.replace(".", ""))


def leer(html):
    """Saca los productos (nombre, precio, precio por kg o litro y tamaño del envase) de una página de búsqueda."""
    sopa = BeautifulSoup(html, "html.parser")
    vistos, productos = set(), []
    for a in sopa.select('a[href$="/p"]'):
        h = a.get("href")
        if h in vistos:
            continue
        vistos.add(h)
        # sube hasta la "tarjeta" que contiene solo este producto
        nodo = a
        while nodo.parent is not None and nodo.parent.name not in ("body", "html"):
            otros = {x.get("href") for x in nodo.parent.select('a[href$="/p"]')} - {h}
            if otros:
                break
            nodo = nodo.parent
        textos = [x.get_text(" ", strip=True) for x in nodo.select('a[href="%s"]' % h)]
        nombre = max(textos, key=len) if textos else ""
        texto = nodo.get_text(" ", strip=True)
        p = re.search(r"\$\s?([\d.]+)", texto)
        if not p or not nombre:
            continue
        precio = num(p.group(1))
        pesos = []
        for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(kg|g|l|ml|cc)\b", nombre, re.I):
            if re.match(r"\s*drenad", nombre[m.end():], re.I):
                continue  # "104 g drenado" no es el peso total del envase
            f = m.group(2).lower()
            pesos.append((float(m.group(1).replace(",", ".")) * {"kg": 1, "g": .001, "l": 1, "ml": .001, "cc": .001}[f], f))
        cant = max(pesos)[0] if pesos else None  # tamaño del envase en kg o litros
        u = re.search(r"\$\s?([\d.]+)\s*x\s*(kg|l|lt|un)\b", texto, re.I)
        mun = re.search(r"\b(\d+)\s*(?:un\b|un\.|unid)", nombre, re.I)
        if u:
            pu, unidad = num(u.group(1)), u.group(2).lower().replace("lt", "l")
            if unidad == "un":
                cant = int(mun.group(1)) if mun else None
        elif pesos:
            base, f = max(pesos)
            pu, unidad = round(precio / base), ("l" if f in ("l", "ml", "cc") else "kg")
        elif mun:
            cant = int(mun.group(1))
            pu, unidad = round(precio / cant), "un"
        else:
            continue
        if re.search(r"aprox", nombre, re.I):
            cant = None  # se vende por pieza de peso variable: se trata como "a granel"
        url = h if h.startswith("http") else BASE + h
        productos.append({"nombre": nombre, "precio": precio, "unidad": unidad, "precio_unidad": pu, "cantidad": cant, "url": url})
    return productos


def sirve(nombre, debe, no):
    t = n(nombre)
    return (not debe or any(w in t for w in debe)) and not any(w in t for w in no)


ESPERADA = {"leche": "l", "huevo": "un"}  # unidad que usa la página (por defecto kg)
PESO_UN = {"cebolla": 200, "choclo": 250, "limon": 100, "manzana": 180, "palta": 200}  # gramos por unidad (aproximado)


def normalizar(id_, p):
    """Deja todos los precios en la misma unidad que usa la página."""
    esperada = ESPERADA.get(id_, "kg")
    if p["unidad"] == esperada:
        return p
    if esperada == "kg" and p["unidad"] == "un" and id_ in PESO_UN:
        p = dict(p)
        p["precio_unidad"] = round(p["precio_unidad"] * 1000 / PESO_UN[id_])
        p["unidad"], p["estimado"], p["cantidad"] = "kg", True, None
        return p
    return None


def buscar(consulta):
    r = requests.get(BASE + "/busqueda", params={"ft": consulta}, headers=CABECERAS, timeout=30)
    r.raise_for_status()
    return r.text


def prueba(consulta):
    html = buscar(consulta)
    open("debug.html", "w", encoding="utf-8").write(html)
    productos = leer(html)
    print(f"Página descargada ({len(html)} caracteres). Productos encontrados: {len(productos)}")
    for p in productos[:8]:
        print(f"  {p['nombre']} | ${p['precio']} | ${p['precio_unidad']} por {p['unidad']}")
    if not productos:
        i = html.find("/p")
        print("No encontré productos. Fragmento de la página alrededor del primer '/p':")
        print(html[max(0, i - 400): i + 600])


def todo():
    res = {}
    for i, (id_, consulta, debe, no) in enumerate(BUSQUEDAS):
        try:
            productos = [p for p in leer(buscar(consulta)) if sirve(p["nombre"], debe, no)]
            productos = [q for q in (normalizar(id_, p) for p in productos) if q]
        except Exception as e:
            print(f"[{id_}] error en '{consulta}': {e}")
            productos = []
        for pr in productos:
            pr["variante"] = consulta
        res.setdefault(id_, []).extend(productos)
        print(f"[{id_}] '{consulta}': {len(productos)} productos")
        if i < len(BUSQUEDAS) - 1:
            time.sleep(random.uniform(*PAUSA))
    salida = {}
    for id_, lista in res.items():
        por_variante = {}
        for pr in {x["url"]: x for x in lista}.values():
            por_variante.setdefault(pr["variante"], []).append(pr)
        # las 3 opciones más baratas de cada variante (por ejemplo: pechuga, trutro, pollo entero)
        salida[id_] = [pr for v in por_variante.values() for pr in sorted(v, key=lambda x: x["precio_unidad"])[:3]]
    lineas = []
    for id_, consulta, _, _ in BUSQUEDAS:
        op = [x for x in salida.get(id_, []) if x["variante"] == consulta]
        if op:
            m = min(op, key=lambda x: x["precio_unidad"])
            lineas.append(f"{id_} | {consulta} | {m['nombre'][:55]} | ${m['precio_unidad']}/{m['unidad']}{' (estimado)' if m.get('estimado') else ''}")
        else:
            lineas.append(f"{id_} | {consulta} | SIN RESULTADOS")
    open("resumen.txt", "w", encoding="utf-8").write("\n".join(lineas) + "\n")
    datos = {"actualizado": date.today().isoformat(), "fuente": "santaisabel.cl", "items": salida}
    with open("precios.json", "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    vacios = [k for k in {b[0] for b in BUSQUEDAS} if not salida.get(k)]
    print(f"Listo. Ingredientes sin resultados: {vacios or 'ninguno'}")
    if len(vacios) > len({b[0] for b in BUSQUEDAS}) / 2:
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--prueba":
        prueba(sys.argv[2])
    else:
        todo()
