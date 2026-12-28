"""sorular.json icindeki her kodu derleyip calistirir, cikti/hata alanlariyla karsilastirir."""
import json, re, subprocess, sys, tempfile, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent
env = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS")}

def kaynak(kod):
    if re.search(r"^\s*(public |abstract |final )*(class|interface)\s", kod, re.M):
        return kod
    imp = "\n".join(l for l in kod.split("\n") if l.startswith("import "))
    gov = "\n".join(l for l in kod.split("\n") if not l.startswith("import "))
    return imp + "\npublic class Main {\npublic static void main(String[] args) {\n" + gov + "\n}\n}\n"

def duz(s): return "\n".join(x.rstrip() for x in s.strip().split("\n") if x.strip())

def kontrol(o):
    if o.get("tur") == "yorum": return None
    with tempfile.TemporaryDirectory() as t:
        Path(t, "Main.java").write_text(kaynak(o["kod"]), encoding="utf-8")
        c = subprocess.run(["javac", "-encoding", "UTF-8", "Main.java"], cwd=t, capture_output=True, text=True, env=env)
        if c.returncode:
            m = re.search(r"error: (.*)", c.stderr); gercek = "DERLEME: " + (m.group(1) if m else c.stderr)
            bek = o.get("derleyici_mesaji") or ""
            return (gercek[9:].strip() in bek or bek.strip() in gercek) and o.get("tur") == "derleme_hatasi", gercek, bek
        r = subprocess.run(["java", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8", "-cp", ".", "Main"], cwd=t,
                           input=str(o.get("girdi") or ""), capture_output=True, text=True, env=env, timeout=30)
        g = duz(r.stdout + "\n" + re.sub(r"\n\s+at .*", "", r.stderr)); b = duz(o.get("cikti") or "")
        return g == b, g, b

if __name__ == "__main__":
    d = json.load(open(KOK / "sorular.json", encoding="utf-8")); isler = [("U", x) for x in d["uygulamalar"]] + [("S", x) for x in d["sorular"]]
    with ThreadPoolExecutor(2) as p: son = list(p.map(lambda a: kontrol(a[1]), isler))
    iyi = 0
    for (t, o), s in zip(isler, son):
        if s is None: print(t, o["no"], "yorum, calistirilmadi"); continue
        if s[0]: iyi += 1
        else: print("FARK", t, o["no"], "\n  gercek:", repr(s[1]), "\n  json  :", repr(s[2]))
    print("eslesen:", iyi, "/", sum(s is not None for s in son))
