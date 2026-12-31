"""Baixa o boletim mais recente da AMA Juazeiro e atualiza precos.json."""
import io, json, re, sys, html, unicodedata, datetime, pathlib, requests, pdfplumber
from urllib.parse import urljoin
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/130 Safari/537.36"}
FRUTAS = {"Acerola": "Acerola", "Goiaba": "Goiaba 1ª", "Manga": "Manga Tommy 1ª",
          "Maracujá": "Maracujá 1ª", "Abacaxi": "Abacaxi", "Caju": "Caju"}

def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c)).lower()

PADROES = {"Acerola": r"acerola", "Goiaba": r"goiaba(?!\s*2)", "Manga": r"manga\s+tommy(?!\s*2)",
           "Maracujá": r"maracuja(?!\s*2)", "Abacaxi": r"abacaxi", "Caju": r"caju"}

def ler(texto, url=""):
    t = sem_acento(texto)
    m = re.search(r"(\d\d)\s*/\s*(\d\d)\s*/\s*(20\d\d)", t)
    f = re.search(r"(20\d\d)-?(\d\d)-?(\d\d)", url.rsplit("/", 1)[-1])
    if f:
        data = "-".join(f.groups())
    elif m:
        data = f"{m[3]}-{m[2]}-{m[1]}"
    else:
        raise ValueError("sem data")
    precos = {}
    for nome, padrao in PADROES.items():
        for resto in re.findall(rf"^\W*{padrao}\b(.*)$", t, re.M):
            n = re.findall(r"\d+(?:\.\d{3})*,\d\d", resto)
            if len(n) >= 2:
                v = float(n[-1].replace(".", "").replace(",", "."))
                if v > 0:
                    precos[nome] = v
                    break
    return data, precos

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
                texto = "\n".join(pg.extract_text() or "" for pg in p.pages)
            data, precos = ler(texto, url)
        except Exception as e:
            print("Ignorado:", url, e)
            continue
        if precos:
            lidos.append((data, precos, url))
            print("Lido:", data, precos)
        else:
            print("Sem frutas:", url, "| letras:", len(texto))
            print(texto[:700])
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
