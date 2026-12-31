"""Lê a tabela de cotações de ceasajuazeiro.com.br e atualiza precos.json."""
import json, re, sys, html, datetime, pathlib, unicodedata, requests
URL = "https://ceasajuazeiro.com.br/?tela=cotacoes"
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/130 Safari/537.36"}
FRUTAS = {"ACEROLA": "Acerola", "GOIABA 1A": "Goiaba", "MANGA TOMMY 1A": "Manga",
          "MARACUJA 1A": "Maracujá", "ABACAXI M": "Abacaxi", "CAJU": "Caju"}
MESES = "JANEIRO FEVEREIRO MARCO ABRIL MAIO JUNHO JULHO AGOSTO SETEMBRO OUTUBRO NOVEMBRO DEZEMBRO".split()

def limpo(t):
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = unicodedata.normalize("NFKD", t)
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).upper().split())

def ler(pagina):
    precos, tabela = {}, {}
    for linha in re.findall(r"<tr[^>]*>(.*?)</tr>", pagina, re.S | re.I):
        c = [limpo(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", linha, re.S | re.I)]
        if len(c) >= 7 and c[0]:
            v = re.search(r"R\$\s*([\d.]+,\d\d)", c[6])
            if v:
                valor = float(v[1].replace(".", "").replace(",", "."))
                nome = FRUTAS.get(c[0], c[0].title())
                if valor > 0:
                    tabela.setdefault(nome, valor)
                    if c[0] in FRUTAS:
                        precos.setdefault(nome, valor)
    d = re.search(r"\b(\d\d) DE (%s) DE (20\d\d)" % "|".join(MESES), limpo(pagina))
    if not d:
        sys.exit("Não achei a data da tabela. precos.json não foi alterado.")
    return f"{d[3]}-{MESES.index(d[2]) + 1:02d}-{d[1]}", precos, tabela

def main():
    r = requests.get(URL, headers=H, timeout=90)
    r.raise_for_status()
    data, precos, tabela = ler(r.text)
    if not precos:
        sys.exit("Não achei as frutas na tabela. precos.json não foi alterado.")
    arq = pathlib.Path("precos.json")
    dados = json.loads(arq.read_text("utf-8")) if arq.exists() else {"frutas": {}}
    for nome, v in precos.items():
        dados["frutas"].setdefault(nome, {})[data] = v
    dados.update(tabela=tabela, boletim=data, fonte=URL, verificado=datetime.date.today().isoformat())
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
    print("Data da tabela:", data, precos, "| faltando:", set(FRUTAS.values()) - set(precos) or "nada")

if __name__ == "__main__":
    main()
