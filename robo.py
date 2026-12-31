"""Baixa o boletim mais recente da AMA Juazeiro e atualiza precos.json."""
import io, json, re, sys, html, datetime, pathlib, requests, pdfplumber
from urllib.parse import urljoin
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/130 Safari/537.36"}
FRUTAS = {"Acerola": "Acerola", "Goiaba": "Goiaba 1ª", "Manga": "Manga Tommy 1ª",
          "Maracujá": "Maracujá 1ª", "Abacaxi": "Abacaxi", "Caju": "Caju"}

def ler(texto):
    d, m, a = re.search(r"Data:\s*(\d\d)/(\d\d)/(\d{4})", texto).groups()
    precos = {}
    for nome, linha in FRUTAS.items():
        r = re.search(rf"^{linha}\s+(?:Cx|Cento|Kg|Sc)\s+\d+(?:\s+[\d.,]+){{3}}\s+([\d.,]+)\s*$", texto, re.M | re.I)
        if r:
            v = float(r[1].replace(".", "").replace(",", "."))
            if v > 0:
                precos[nome] = v
    return f"{a}-{m}-{d}", precos

LISTA = "https://www.divulgapetrolina.com/category/cotacao-dos-hortifrutigranjeiros/"

def baixar(url):
    r = requests.get(url, headers=H, timeout=90)
    r.raise_for_status()
    return r

def hrefs(url):
    return [urljoin(url, html.unescape(x)) for x in re.findall(r'href=["\']([^"\'#]+)["\']', baixar(url).text)]

def pdf_ok(u):
    return "/uploads/" in u and u.lower().endswith(".pdf")

def links():
    da_lista = hrefs(LISTA)
    achados = [u for u in da_lista if pdf_ok(u)]
    posts = list(dict.fromkeys(u for u in da_lista if re.search(r"/20\d\d/\d\d/.*(cotacao|precos)", u) and "?" not in u))
    for post in posts[:8]:
        try:
            achados = [u for u in hrefs(post) if pdf_ok(u)] + achados
        except Exception as e:
            print("Publicação não abriu:", post, e)
    achados = list(dict.fromkeys(achados))
    print("Boletins em PDF encontrados:", len(achados))
    return achados[:15]

def main():
    arq = pathlib.Path("precos.json")
    dados = json.loads(arq.read_text("utf-8")) if arq.exists() else {"frutas": {}}
    lidos = []
    for url in links():
        try:
            with pdfplumber.open(io.BytesIO(baixar(url).content)) as p:
                data, precos = ler("\n".join(pg.extract_text() or "" for pg in p.pages))
        except Exception as e:
            print("Ignorado:", url, e)
            continue
        if precos:
            lidos.append((data, precos, url))
            print("Lido:", data, precos)
    if not lidos:
        sys.exit("Nenhum boletim lido. precos.json não foi alterado.")
    for data, precos, _ in sorted(lidos):
        for nome, v in precos.items():
            dados["frutas"].setdefault(nome, {})[data] = v
    data, precos, url = max(lidos)
    dados.update(boletim=data, fonte=url, verificado=datetime.date.today().isoformat())
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
    print("Mais recente:", data, "| faltando:", set(FRUTAS) - set(precos) or "nada")

if __name__ == "__main__":
    main()
