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

SITE = "https://www.juazeiro.ba.gov.br"
LISTAS = [SITE + "/category/autarquia-municipal-de-abastecimento-ama/",
          SITE + "/category/autarquia-municipal-de-abastecimento-ama/page/2/"]

def baixar(url):
    r = requests.get(url, headers=H, timeout=90)
    r.raise_for_status()
    return r

def hrefs(url):
    return [urljoin(url, html.unescape(x)) for x in re.findall(r'href=["\']([^"\'#]+)["\']', baixar(url).text)]

def posts():
    vistos = []
    for lista in LISTAS:
        try:
            for u in hrefs(lista):
                nome = u.rstrip("/").rsplit("/", 1)[-1]
                if u.startswith(SITE) and "cotacao" in nome and "/category/" not in u and "?" not in u and u not in vistos:
                    vistos.append(u)
        except Exception as e:
            print("Lista não abriu:", lista, e)
    print("Publicações de cotação encontradas:", len(vistos))
    return vistos

def links():
    for post in posts()[:12]:
        try:
            achados = hrefs(post)
        except Exception as e:
            print("Publicação não abriu:", post, e)
            continue
        pdfs = [u for u in achados if ".pdf" in u.lower()]
        for u in achados:
            d = re.search(r"drive\.google\.com/(?:file/d/|open\?id=)([\w-]+)", u)
            if d:
                pdfs.append("https://drive.google.com/uc?export=download&id=" + d[1])
        print(post, "->", pdfs or "sem PDF")
        yield from pdfs

def main():
    arq = pathlib.Path("precos.json")
    dados = json.loads(arq.read_text("utf-8")) if arq.exists() else {"frutas": {}}
    melhor = None
    lidos = 0
    for url in links():
        try:
            with pdfplumber.open(io.BytesIO(baixar(url).content)) as p:
                data, precos = ler("\n".join(pg.extract_text() or "" for pg in p.pages))
        except Exception as e:
            print("Ignorado:", url, e)
            continue
        if precos and (not melhor or data > melhor[0]):
            melhor = (data, precos, url)
        lidos += 1
        if lidos >= 4:
            break
    if not melhor:
        sys.exit("Nenhum boletim lido. precos.json não foi alterado.")
    data, precos, url = melhor
    for nome, v in precos.items():
        dados["frutas"].setdefault(nome, {})[data] = v
    dados.update(boletim=data, fonte=url, verificado=datetime.date.today().isoformat())
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
    print("Boletim", data, precos, "| faltando:", set(FRUTAS) - set(precos) or "nada")

if __name__ == "__main__":
    main()
