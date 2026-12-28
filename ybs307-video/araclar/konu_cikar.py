"""PDF s.2-28 -> konu.json: baslik, madde, tablo, kod ve resimler sirayla, slayttaki ifadeyle."""
import json, re, statistics
from pathlib import Path
import pdfplumber
K = Path(__file__).resolve().parent.parent; OGE = []
with pdfplumber.open(K/"YBS307_Final_Hazirlik.pdf") as pdf:
    for n in range(2, 29):
        pg = pdf.pages[n-1]; par = []
        tb = [t for t in pg.find_tables() if len(t.rows) > 1 or len(t.rows[0].cells) > 1]
        for t in tb: par.append((t.bbox[1], "tablo", [[(c or "").replace("\n", " ") for c in r] for r in t.extract()]))
        for i in pg.images: par.append((i["top"], "resim", [round(i[k], 1) for k in ("x0", "top", "x1", "bottom")]))
        kod = []
        for l in pg.extract_text_lines(return_chars=True, x_tolerance=1.5):
            y = (l["top"]+l["bottom"])/2; ch = [c for c in l["chars"] if c["text"].strip()]
            if any(t.bbox[1] <= y <= t.bbox[3] and t.bbox[0]-1 <= l["x0"] <= t.bbox[2] for t in tb) or re.fullmatch(r"\d+ / 59", l["text"].strip()): continue
            if any(i["top"] < y < i["bottom"] and i["x0"] < l["x0"] < i["x1"] for i in pg.images): continue
            mono = sum("Mono" in c["fontname"] for c in ch) > len(ch)*.8
            boy = round(statistics.median(c["size"] for c in ch), 1); kalin = "Bold" in ch[min(3, len(ch)-1)]["fontname"]
            if mono: kod.append((l["top"], l["x0"], ch[0]["width"], ch, l["text"])); continue
            t = l["text"].strip(); sl = ""
            if (m := re.search(r"\s*Slayt ([\d\-]+)\s*$", t)) and boy >= 11: sl = m[1]; t = t[:m.start()].strip()
            if boy > 13: tip = "h1"
            elif boy >= 11: tip = "h2"
            elif re.match(r"^•", t): tip = "b1"
            elif re.match(r"^\d\. ", t) and l["x0"] < 60: tip = "b1"
            elif re.match(r"^◦", t): tip = "b2"
            elif re.match(r"^▪", t): tip = "b3"
            else: tip = "dvm"
            par.append((l["top"], tip, (re.sub(r"^[•◦▪]\s*", "", t), sl, kalin)))
        blok = []
        for k in kod:
            if blok and k[0]-blok[-1][-1][0] < 22: blok[-1].append(k)
            else: blok.append([k])
        for b in blok:
            x0 = min(k[1] for k in b); w = statistics.median(k[2] for k in b); sat = []
            for top, x, _, ch, _ in b:
                s = ""; son = x0
                for c in ch:
                    bos = round((c["x0"]-son)/w) if s or c["x0"] > x0 else 0
                    s += " "*max(0, bos)+c["text"]; son = c["x0"]+w*len(c["text"])
                sat.append(s)
            par.append((b[0][0], "kod", "\n".join(sat)))
        for y, tip, v in sorted(par, key=lambda p: p[0]):
            if tip == "dvm":
                if OGE and OGE[-1]["tip"] in ("b1","b2","b3","h1","not"): OGE[-1]["metin"] += " "+v[0]
                else: OGE.append({"sayfa": n, "tip": "not", "metin": v[0]})
            elif tip in ("tablo",): OGE.append({"sayfa": n, "tip": tip, "hucre": v})
            elif tip == "resim": OGE.append({"sayfa": n, "tip": tip, "kutu": v})
            elif tip == "kod": OGE.append({"sayfa": n, "tip": tip, "metin": v})
            else: OGE.append({"sayfa": n, "tip": tip, "metin": v[0], **({"slayt": v[1]} if v[1] else {}), **({"kalin": True} if v[2] else {})})
s = {}
for o in OGE: s[o["sayfa"]] = s.get(o["sayfa"], 0)+1; o["id"] = f"{o['sayfa']}.{s[o['sayfa']]}"
Y = []                                                       # PDF'te ayni satira dusen basliklari ayir, kucuk notlari at
for o in OGE:
    m = o.get("metin", "")
    if o["tip"] == "h1" and m.startswith("Polimorfizim"): Y[-1]["metin"] += " " + m; continue
    for kes in (" Slayt 4-7 (", " Slayt 22'deki Diz", " Kavramlar 4 (pptx)", " Bölüm 1'deki metin", " Sitedeki soruları"):
        if kes in m: o["metin"] = m = m[:m.index(kes)]
    if m == "Diziler Slayt 10-11": o.update(tip="h2", metin="Diziler", slayt="10-11")
    Y.append(o)
    if m.endswith("(JDBC) Giriş Slayt 2"): o["metin"] = m[:-14]; Y.append({"sayfa": o["sayfa"], "tip": "h2", "metin": "Giriş", "slayt": "2", "id": "22.3b"})
OGE = Y
json.dump(OGE, open(K/"konu.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
import subprocess
(K/"resim").mkdir(exist_ok=True); D = 330
from PIL import Image
for n in sorted({o["sayfa"] for o in OGE if o["tip"] == "resim"}):
    subprocess.run(["pdftoppm", "-r", str(D), "-f", str(n), "-l", str(n), "-png", "-singlefile", str(K/"YBS307_Final_Hazirlik.pdf"), "/tmp/_sayfa"], check=True)
    im = Image.open("/tmp/_sayfa.png").convert("RGB")
    for o in OGE:
        if o["tip"] == "resim" and o["sayfa"] == n: im.crop([round(v*D/72) for v in o["kutu"]]).save(K/f"resim/{o['id']}.png")
