"""11 parcanin icerik listesini cikarir ve eksik/cift var mi diye dogrular -> icerik_listesi.md / icerik.json"""
import json, re
from pathlib import Path
import pdfplumber
K = Path(__file__).resolve().parent.parent
d = json.load(open(K/"sorular.json", encoding="utf-8"))
AD = {1:"java_giris",2:"diziler",3:"oop",4:"jdbc",5:"hatalar",6:"uygulamalar",7:"sorular_001_020",8:"sorular_021_058",9:"sorular_059_094",10:"sorular_095_123",11:"sorular_124_139"}
bol = {"1.1":1,"1.2":2,"1.3":3,"1.4":3,"1.5":3,"1.6":4}
P = {n:[] for n in AD}; suan=None; sayac=0
with pdfplumber.open(K/"YBS307_Final_Hazirlik.pdf") as pdf:
    for n in range(2,29):
        pg = pdf.pages[n-1]
        for l in pg.extract_text_lines(return_chars=True):
            bas=[c for c in l["chars"] if c["x0"]<pg.width*0.86 and c["text"].strip()]
            if not bas: continue
            boy=max(set(round(c["size"],1) for c in bas), key=lambda s:sum(round(c["size"],1)==s for c in bas)); kalin="Bold" in bas[0]["fontname"]
            t=re.sub(r"\s+Slayt [\d\-]+$","",l["text"]).strip()
            m=re.match(r"(1\.[1-6]) ",t)
            if boy>14 and m: suan=bol[m[1]]
            if t.startswith("Bölüm 2"): suan=5
            if suan and boy>14 and kalin and not m and P[suan] and P[suan][-1]["duzey"]==0 and not t.startswith(("Bölüm","Sitedeki")): P[suan][-1]["baslik"]+=" "+t; continue
            if suan and boy>=11 and kalin: P[suan].append({"sayfa":n,"duzey":1 if boy<14 else 0,"baslik":t}); sayac+=1
            elif suan and suan<5 and boy==10.5 and kalin: P[suan].append({"sayfa":n,"duzey":2,"baslik":t.lstrip("• ")}); sayac+=1
P[6]=[{"no":u["no"],"baslik":u["baslik"]} for u in d["uygulamalar"]]
for n,(a,b) in {7:(1,20),8:(21,58),9:(59,94),10:(95,123),11:(124,139)}.items():
    P[n]=[{"no":s["no"],"tur":s["tur"],"baslik":s["baslik"]} for s in d["sorular"] if a<=s["no"]<=b]
nolar=[x["no"] for n in range(7,12) for x in P[n]]
assert sorted(nolar)==list(range(1,140)) and [x["no"] for x in P[6]]==list(range(1,24)), "eksik ya da cift numara"
json.dump({f"{n:02d}_{AD[n]}":v for n,v in P.items()},open(K/"icerik.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
with open(K/"icerik_listesi.md","w",encoding="utf-8") as f:
    for n,v in P.items():
        f.write(f"\n## {n:02d}_{AD[n]} ({len(v)} madde)\n\n")
        for x in v: f.write(f"- {x['no']}. {x['baslik']}\n" if "no" in x else "  "*x["duzey"]+f"- s.{x['sayfa']} {x['baslik']}\n")
print({n:len(v) for n,v in P.items()}, "PDF basligi:",sayac, "soru:",len(nolar))
