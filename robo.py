"""Baixa o boletim mais recente da AMA Juazeiro e atualiza precos.json."""
import io, json, re, sys, datetime, pathlib, requests, pdfplumber
API = "https://www.juazeiro.ba.gov.br/wp-json/wp/v2/posts"
H = {"User-Agent": "Mozilla/5.0 CotaFruta"}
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

def links():
    r = requests.get(API, params={"search": "cotação", "per_page": 15, "orderby": "date"}, headers=H, timeout=60)
    r.raise_for_status()
    for post in r.json():
        yield from re.findall(r'href="([^"]+\.pdf)"', post["content"]["rendered"], re.I)

def main():
    arq = pathlib.Path("precos.json")
    dados = json.loads(arq.read_text("utf-8")) if arq.exists() else {"frutas": {}}
    for url in links():
        try:
            pdf = requests.get(url, headers=H, timeout=90)
            pdf.raise_for_status()
            with pdfplumber.open(io.BytesIO(pdf.content)) as p:
                data, precos = ler("\n".join(pg.extract_text() or "" for pg in p.pages))
        except Exception as e:
            print("Ignorado:", url, e)
            continue
        if not precos:
            continue
        for nome, v in precos.items():
            dados["frutas"].setdefault(nome, {})[data] = v
        dados.update(boletim=data, fonte=url, verificado=datetime.date.today().isoformat())
        arq.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
        falta = set(FRUTAS) - set(precos)
        print("Boletim", data, precos, "| faltando:", falta or "nada")
        return
    sys.exit("Nenhum boletim lido. precos.json não foi alterado.")

if __name__ == "__main__":
    main()
