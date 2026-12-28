"""python3 iz_al.py 10 44 88  -> iz/soru_010.json ... (satirlar sorular.json'daki kod satiri numarasina cevrilir)"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from java_dogrula import kaynak, env, KOK, duz
d = json.load(open(KOK/"sorular.json", encoding="utf-8"))
def al(tip, no):
    o = next(x for x in d["uygulamalar" if tip=="uygulama" else "sorular"] if x["no"] == no)
    if o.get("tur") == "yorum": return f"{no} yorum"
    src = kaynak(o["kod"]); satirlar = src.split("\n"); ilk = [l for l in o["kod"].split("\n") if not l.startswith("import ")][0]
    kay = 0 if src == o["kod"] else satirlar.index(ilk) - o["kod"].split("\n").index(ilk)
    n = len(o["kod"].split("\n")); yol = KOK/f"iz/{tip}_{no:03d}.json"; yol.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        Path(t,"Main.java").write_text(src, encoding="utf-8")
        c = subprocess.run(["javac","-g","-encoding","UTF-8","Main.java"], cwd=t, env=env, capture_output=True, text=True)
        if o.get("tur") == "derleme_hatasi":
            sat = [int(x)-kay for x in re.findall(r"Main\.java:(\d+): error", c.stderr)]; assert sat
            yol.write_text(json.dumps({"hata_satiri": sat[0], "hepsi": sat})); return f"{no} hata satiri {sat}"
        r = subprocess.run(["java","--add-modules","jdk.jdi",str(KOK/"araclar/Izle.java"),t,str(o.get("girdi") or "")], capture_output=True, text=True, env=env, encoding="utf-8", input="")
    iz = json.loads(r.stdout)
    for e in iz:
        e["satir"] = e["satir"]-kay if 0 < e["satir"]-kay <= n else 0
        e["cikti"] = "\n".join(l for l in re.sub(r"\n\s+at [^\n]*", "", e["cikti"]).split("\n"))
    if duz(iz[-1]["cikti"]) != duz(o["cikti"]): return f"{no} UYUSMUYOR {iz[-1]['cikti']!r}"
    with open(yol,"w",encoding="utf-8") as f: f.write("[\n"+",\n".join(json.dumps(e,ensure_ascii=False) for e in iz)+"\n]")
    return f"{no} {len(iz)} adim"
if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor
    isler = [("uygulama", int(a[1:])) if a[0]=="u" else ("soru", int(a)) for a in sys.argv[1:]] or [("soru", n) for n in range(1,140)]
    with ThreadPoolExecutor(2) as p: print(" | ".join(p.map(lambda x: al(*x), isler)))
