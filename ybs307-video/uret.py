#!/usr/bin/env python3
"""YBS 307 video ureticisi.
  python3 uret.py 00_deneme                 -> edge-tts sesi (olmazsa macOS 'say')
  python3 uret.py 00_deneme --ses say       -> yalnizca macOS sesi
  python3 uret.py 00_deneme --ses sessiz    -> sessiz onizleme (sureler TAHMIN, altyazi gomulu)
"""
import argparse, asyncio, hashlib, html, json, math, os, re, shutil, subprocess, sys, wave, zipfile
from pathlib import Path
K = Path(__file__).resolve().parent
FPS, SR = 30, 48000
ORNEK = SR // FPS
SES, HIZ = "tr-TR-AhmetNeural", "+8%"
ARA = 0.28            # cumleler arasi bosluk (sn)
GERI = 5              # geri sayim (sn)
ONB = K / "onbellek"; SURUM = "s3"

def h(*a): return hashlib.sha256(json.dumps(a, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:20]
def calistir(*a): 
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True)
    if r.returncode: sys.exit(f"HATA: {' '.join(map(str, a))[:300]}\n{r.stderr[-1500:]}")
    return r.stdout

# ---------- metin ----------
OK = json.load(open(K / "okunus.json", encoding="utf-8"))
KEL = sorted(OK["kelimeler"].items(), key=lambda x: -len(x[0]))
def okunus(soz):
    def cevir(m):
        t = m[1]
        if t in OK["ozel"]: return OK["ozel"][t]
        t = t.replace("rs.next()", "rs.next")
        for a, b in OK["kurallar"]: t = re.sub(a, b, t)
        return re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"`([^`]+)`", cevir, soz)
    for a, b in OK["cumle"]: t = re.sub(a, b, t)
    d = OK["kelimeler"]
    return re.sub("(?<![\\w.])(" + "|".join(re.escape(k) for k, _ in KEL) + ")(?!\\w)", lambda m: d[m[1]], t)
def gorunen(soz): return soz.replace("`", "")

# ---------- durumlar ----------
def oku_txt(yol):
    """'satir[,vurgu] once > sonra | soz || not' bicimindeki metni adimlara cevirir."""
    sah = []
    for no, l in enumerate(open(yol, encoding="utf-8"), 1):
        l = l.rstrip("\n")
        if not l.strip(): continue
        if l.startswith("# "): sah.append({"soru": int(l[2:]) if l[2:].strip().isdigit() else l[2:].strip(), "adimlar": []}); continue
        if l.startswith("? ") and str(sah[-1]["soru"])[0] == "u":
            z, _, nt = l[2:].partition(" || "); sah[-1]["adimlar"].append({"soz": z.strip(), "not": nt.strip(), "tip": "istek"}); continue
        if l.startswith("? "): sah[-1]["adimlar"] += [{"soz": l[2:].strip(), "tip": "soru"}, {"tip": "geri_sayim"}]; continue
        bas, _, kal = l.partition(" | "); soz, _, nt = kal.partition(" || ")
        a = {"soz": soz.strip(), "not": nt.strip().replace("\\n", "\n")}; bas = bas.strip()
        assert soz.strip() and (bas[0] in "=~" or bas[0].isdigit()), f"{yol}:{no}: {l}"
        dg = lambda t: dict(x.strip().split("=", 1) for x in re.findall(r"!?[\w.]+=(?:\w+\([^)]*\)|[^,]+)", t))
        if bas[0] == "=": a["tip"] = "cevap"
        elif bas[0] == "~":
            v, _, g = bas[1:].partition(">"); a["vurgu"] = [int(x) for x in v.split(",")]; a["goster"] = {k[1:]: x for k, x in dg(g).items()}
        else:
            m = re.match(r"(\d+)([,\d]*)\s*([^>]*)(?:>(.*))?$", bas); a["satir"] = int(m[1]); a["once"] = dg(m[3] or ""); a["sonra"] = dg(m[4] or "")
            if m[2]: a["vurgu"] = [a["satir"]] + [int(x) for x in m[2].split(",") if x]
        sah[-1]["adimlar"].append(a)
    return sah
def tum_durumlar(ad):
    if ad[:2] != "02": return durumlar(oku_parca(ad))
    return konu_durumlar([K / "metin/02a.txt", K / "metin/02b.txt"]) + durumlar({"sahneler": oku_txt(K / "metin/02c.txt")})
def bolum_adi(d, onceki):
    if d["tip"] == "konu": return onceki if d["mod"] != "kapak" else (f"{d['etiket']} {d['metin']}" if d["etiket"] else d["metin"])
    return f"{d.get('etiket') or 'Soru ' + str(d['no'])} - {d['baslik']}"
def oku_parca(ad):
    if ad == "00_deneme": return {"dosya": ad, "sahneler": [x for x in oku_parca("01_kod_ciktilari")["sahneler"] if x["soru"] in (10, 44, 88)]}
    y = K / f"metin/{ad}.json"
    if y.exists(): return json.load(open(y, encoding="utf-8"))
    sah = [x for p in sorted((K / "metin").glob(ad[:2] + "*.txt")) for x in oku_txt(p)]
    return {"dosya": ad, "sahneler": sorted(sah, key=lambda x: x["soru"])}

def izle(iz, konum, a, yer):
    """Metindeki adimi gercek calisma izinde bulur; soylenen degerler izle uyusmazsa durur."""
    esit = lambda deg, ist: all(str(deg.get(k)) == str(v) for k, v in (ist or {}).items() if k[0] != "!")
    for n in range(konum, len(iz) - 1):
        if iz[n]["satir"] == a["satir"] and esit(iz[n]["deg"], a.get("once")) and esit(iz[n + 1]["deg"], a.get("sonra")): return n
    return None

def iz_oku(ad, _d={}):
    tek = K / "iz/izler.json"
    if tek.exists():
        if not _d: _d.update(json.load(open(tek, encoding="utf-8")))
        if ad in _d: return _d[ad]
    return json.load(open(K / f"iz/{ad}.json", encoding="utf-8"))
METOT = {"<init>": "kurucu", "<clinit>": "static blok"}
def durumlar(parca):
    veri = json.load(open(K / "sorular.json", encoding="utf-8")); cik = []; sorun = []
    for sh in parca["sahneler"]:
        uyg = str(sh["soru"])[0] == "u"
        s = next(x for x in veri["uygulamalar" if uyg else "sorular"] if x["no"] == (int(sh["soru"][1:]) if uyg else sh["soru"])); kod = s["kod"].split("\n"); tur = s.get("tur") or "cikti"
        iz = iz_oku(f"{'uygulama' if uyg else 'soru'}_{s['no']:03d}") if tur != "yorum" else []
        hatali = []
        if tur == "derleme_hatasi": hatali, iz = [iz["hata_satiri"]], []
        adlar = []
        for e in iz:
            for k in e["deg"]:
                if k not in adlar: adlar.append(k)
        diziler = [k for k in adlar if any(isinstance(e["deg"].get(k), list) for e in iz)]
        tek = len(adlar) - len(diziler) <= 5 and len({e["metot"] for e in iz}) <= 2
        fe = {i + 1: m.groups() for i, l in enumerate(kod) if (m := re.search(r"for \(\s*[\w\[\]]+ (\w+) : (\w+)\)", l))}
        sonhal = {}; konum, deg, metin, met, taban = 0, {}, "", "main", dict(no=s["no"], bolum=s["bolum"], baslik=s["baslik"], kod=s["kod"], tur=tur, diziler=diziler)
        if uyg: taban["etiket"] = f"Uygulama {s['no']}"
        for i, a in enumerate(sh["adimlar"]):
            yer = f"soru {s['no']} adim {i + 1}"; tip = a.get("tip", "iz")
            if tip == "cevap" and tur == "derleme_hatasi": tip = "hata"
            if tip == "cevap" and tur == "yorum": tip = "yorum"
            d = dict(taban, tip=tip, vurgu=[], yeni=[], isaret={}, adlar=[], metot="", **{"not": a.get("not", "")})
            if tip == "istek": cik.append((dict(d, tip="iz", deg={}, cikti=""), a["soz"])); continue
            if tip == "geri_sayim":
                for g in range(GERI, 0, -1): cik.append((dict(d, sayi=g, deg={}, cikti="", tip="soru"), None))
                continue
            if tip == "iz":
                if "satir" in a:
                    n = izle(iz, konum, a, yer)
                    if n is None: sorun.append(f"{yer}: {a['satir']} {a['once']} > {a['sonra']} | {a['soz'][:50]}"); continue
                    deg, metin, met = dict(iz[n + 1]["deg"]), iz[n + 1]["cikti"], iz[n + 1]["metot"]
                    elle = {k[1:]: v for k, v in (a.get("sonra") or {}).items() if k[0] == "!"}
                    if met in (iz[n]["metot"], "son"):              # bu satirdan sonra kapsam disina cikanlar son degeriyle gorunsun
                        if met == "son": met = iz[n]["metot"]
                        for k, v in iz[n]["deg"].items():
                            if k in deg: continue
                            if re.search(rf"(?<![\w.]){re.escape(k)}\s*([-+*/%^]?=(?!=)|\+\+|--)|(\+\+|--)\s*{re.escape(k)}\b", kod[a["satir"] - 1]):
                                if k not in elle and not re.search(r"for\s*\(", kod[a["satir"] - 1]): sorun.append(f"{yer}: {k} bu satirda degisiyor, izde gorunmuyor; !{k}=... gerekli")
                                continue
                            deg[k] = v
                    deg.update(elle); esk = sonhal.get(met, {}); ayni = iz[n]["deg"] if iz[n]["metot"] == met else esk
                    d["yeni"] = [k for k in deg if k not in diziler and (deg[k] != ayni.get(k) or deg[k] != esk.get(k))]; sonhal[met] = deg
                    konum = n + 1; d["vurgu"] = a.get("vurgu", [a["satir"]])
                else:
                    d["vurgu"] = a["vurgu"]
                    if a.get("goster"): deg = dict(deg, **a["goster"]); d["yeni"] = list(a["goster"])
                for sat, (x, dz) in fe.items():
                    if x in deg: d["isaret"][dz] = sum(e["satir"] == sat for e in iz[:konum]) - 1
                d["adlar"] = [k for k in adlar if tek or k in deg]
                if len({e["metot"] for e in iz if e["metot"] != "son"}) > 1: d["metot"] = METOT.get(met, met) if met != "son" else ""
            if tip == "cevap": deg, metin = {}, s["cikti"]
            if tip == "hata": d["hatali"] = hatali; d["mesaj"] = s["derleyici_mesaji"]
            d.update(deg=deg, cikti=metin); cik.append((d, a["soz"]))
        if iz:
            duz = lambda t: [l.rstrip() for l in t.split("\n") if l.strip()]
            if duz(iz[-1]["cikti"]) != duz(s["cikti"]): sorun.append(f"soru {s['no']}: iz ciktisi json'dan farkli")
    if sorun: print("\n".join(sorun)); sys.exit(f"{len(sorun)} METIN-IZ SORUNU")
    return cik

def cumleler(t):
    p = re.split(r"(?<=[.?])\s+(?=[A-ZÇĞİÖŞÜ`0-9])", t); c = []
    for x in p:
        if c and (re.search(r"(vb\.|\d\.)$", c[-1]) and len(c[-1]) < 4 or len(x) < 12 or len(c[-1]) + len(x) < 70): c[-1] += " " + x
        else: c.append(x)
    return c
def okuma(t):
    t = re.sub(r"^(\d)\. ", r"\1: ", t.strip()).rstrip(",:; ")
    return t.replace(" → ", ", yani ").replace("“", "").replace(" & ", " ve ").replace("(=) ", "").replace(" / ", " ve ").replace("Connector/J", "Connector J").replace("/", " ya da ")
def konu_durumlar(yollar):
    og = json.load(open(K / "konu.json", encoding="utf-8")); no = {o["id"]: o for o in og}; sira = [o["id"] for o in og]; cik = []; gor = set(); sup = []
    h1 = h2 = None; liste = []; ust = {}
    def son_ust(i): return [x for x in ust.values() if x != i]
    for yol in yollar:
        for ln, l in enumerate(open(yol, encoding="utf-8"), 1):
            l = l.rstrip("\n")
            if not l.strip(): continue
            bas, _, soz = l.partition(" | "); bas, _, oku = bas.partition(" = "); m = re.match(r"([\d.]+b?)(?:\s+(r?)([\d,]+))?$", bas.strip()); assert m and m[1] in no, f"{yol}:{ln}: {l}"
            o = no[m[1]]; vur = [int(x) for x in m[3].split(",")] if m[3] else []; ilk = o["id"] not in gor; gor.add(o["id"]); t = o["tip"]; sozler = []
            if t == "h1":
                h1 = re.sub(r"^Bölüm 2 – ", "", o["metin"]); h1k = re.sub(r"\s*\([^)]*\)", "", h1); liste, ust, h2 = [], {}, None
                d = dict(no=o["id"], id=o["id"], tip="konu", mod="kapak", etiket="", baslik=re.sub(r"^1\.\d ", "", h1k), slayt="", metin=re.sub(r"^1\.\d ", "", h1k), ek="Konu anlatımı" if h1[0] == "1" else "Slaytta ve sitede")
                cik += [(d, x) for x in cumleler(soz)]; continue
            if t == "h2": h2 = o; liste, ust = [], {}
            et = re.match(r"1\.\d", h1); taban = dict(no=o["id"], id=o["id"], tip="konu", etiket=et[0] if et else "Hatalar", baslik=h2["metin"] if h2 else h1, slayt=(h2 or {}).get("slayt", ""))
            if t == "h2":
                d = dict(taban, mod="kapak", metin=o["metin"], ek=re.sub(r"\s*\([^)]*\)", "", h1)); cik += [(d, x) for x in [oku or okuma(o["metin"])] + (cumleler(soz) if soz else [])]; continue
            cap = liste[-1][1] if liste else ""
            if t in ("b1", "b2", "b3"):
                sv = int(t[1])
                if ilk: liste.append([sv, o["metin"]]); ust = {k: v for k, v in ust.items() if k < sv}; ust[sv] = len(liste) - 1
                i = len(liste) - 1; assert liste[i][1] == o["metin"], f"{yol}:{ln} sira"
                d = dict(taban, mod="liste", ogeler=[list(x) for x in liste], aktif=i, ustler=son_ust(i))
                if ilk:
                    rk = oku or okuma(o["metin"])
                    if not oku and re.search(r"[=*/<>&|+→%#{}\[\]]|\d-\d", re.sub(r"`[^`]*`", "", rk)): sup.append(f"{o['id']}: {rk}")
                    sozler += cumleler(rk)
                sozler += cumleler(soz) if soz else []
            elif t == "resim": d = dict(taban, mod="resim", cap=cap); sozler = cumleler(soz)
            elif t == "tablo": d = dict(taban, mod="tablo", hucre=o["hucre"], vurgu=vur, cap=cap, bas=len(o["hucre"][0]) > 1 and o["id"] not in ("3.24", "13.16")); sozler = cumleler(soz)
            else: d = dict(taban, mod="kod", metin=o["metin"], vurgu=vur, cap=cap); sozler = cumleler(soz)
            assert sozler, f"{yol}:{ln} metinsiz"; cik += [(d, x) for x in sozler]
    eksik = [i for i in sira if i not in gor and i != "2.1"]
    if eksik: print("ATLANAN MADDELER:", eksik); sys.exit(1)
    if sup: print("OKUNUSU KONTROL ET:\n  " + "\n  ".join(sup))
    return cik

# ---------- goruntu ----------
def renkli(kod):
    from pygments.lexers import JavaLexer
    from pygments.token import Token
    sat = [""]
    for t, v in JavaLexer(stripnl=False, ensurenl=False).get_tokens(kod):
        c = "k" if t in Token.Keyword else "m" if t in Token.Literal.String else "y" if t in Token.Literal.Number else "c" if t in Token.Comment else "o" if t in Token.Operator or t in Token.Punctuation else ""
        for i, p in enumerate(v.split("\n")):
            if i: sat.append("")
            if p: sat[-1] += f'<span class="{c}">{html.escape(p)}</span>' if c else html.escape(p)
    return sat

def konu_govde(d, alt):
    e = html.escape; ust = f'<div id="ust"><b>{e(d["etiket"])}</b><i>{e(d["baslik"])}</i><s>{"Slayt " + d["slayt"] if d["slayt"] else ""}</s></div>'
    altb = f'<div id="alt">{e(alt)}</div>' if alt else ""; m = d["mod"]
    ic = lambda t: re.sub(r"`([^`]*)`", r'<code style="font-family:Kod;font-size:.92em">\1</code>', e(t))
    if m == "kapak": return f'<div id="kap"><p>{e(d["ek"])}</p><h1>{e(d["metin"])}</h1></div>{altb}'
    if m == "liste":
        og = "".join(f'<div class="s{sv}{" a" if i == d["aktif"] else ""}{" ust" if i in d["ustler"] else ""}">{ic(t)}</div>' for i, (sv, t) in enumerate(d["ogeler"]))
        return f'{ust}<div id="lis">{og}</div>{altb}'
    cap = f'<div id="cap">{ic(d["cap"])}</div>' if d["cap"] else ""
    if m == "resim": return f'{ust}<div id="tam">{cap}<div id="rk"><img src="resim/{d["id"]}.png"></div></div>{altb}'
    if m == "tablo":
        kf = all(len(c) < 9 for r in d["hucre"][1:] for c in r[:1]) and any(re.search(r"[=<>&|+*%]", r[0]) for r in d["hucre"])
        sat = "".join(f'<tr class="{"v" if i + 1 in d["vurgu"] else "t" if i == 0 and d["bas"] else ""}">' + "".join(f"<td>{e(c)}</td>" for c in r) + "</tr>" for i, r in enumerate(d["hucre"]))
        return f'{ust}<div id="tam">{cap}<table id="tb" class="{"odt" if d["vurgu"] else ""}{" md" if kf and max(len(c) for r in d["hucre"] for c in r) < 40 else ""}">{sat}</table></div>{altb}'
    sat = renkli(d["metin"]); ham = d["metin"].split("\n"); N = len(ham); kap = 1 if d["cap"] else 0; en = 19 - kap * (1 + (len(d["cap"]) > 95)); g = min(N, en)
    boy = max(28, min(40, int(1650 / (max(map(len, ham)) * .6021)), int((760 - 70 * kap) / (g * 1.4)))); bas = 1
    if N > en and d["vurgu"]: bas = max(1, min(N - en + 1, max(d["vurgu"]) - en + 3 if max(d["vurgu"]) > en - 1 else 1))
    k = "".join(satir_html(d, sat, i) for i in range(bas, bas + g))
    return f'{ust}<div id="tam">{cap}<div id="kod" class="p dar {"odak" if d["vurgu"] else ""}" style="font-size:{boy}px">{k}</div></div>{altb}'
def satir_html(d, sat, i):
    c = (" v" if i in d["vurgu"] else "") + (" h" if i in d.get("hatali", []) else "")
    return f'<div class="st{c}"><span class="n">{i}</span><code style="font-family:Kod">{sat[i - 1]}</code></div>'
def govde(d, alt):
    if d["tip"] == "konu": return konu_govde(d, alt)
    e = lambda t: html.escape(t.replace("\x00", "\\0")); sat = renkli(d["kod"]); ham = d["kod"].split("\n"); N = len(ham); mw = max(map(len, ham)); soru = d["tip"] == "soru"
    ust = f'<div id="ust"><b>{d.get("etiket") or "Soru " + str(d["no"])}</b><i>{e(d["baslik"])}</i><s>{e(d["bolum"])}</s></div>'
    altb = f'<div id="alt">{e(alt)}</div>' if alt else ""; sayi = d.get("sayi", GERI); hep = range(1, N + 1)
    sinif = "odak" if d["vurgu"] or d.get("hatali") else ""
    ne = "Cevap nedir?" if d["tur"] == "yorum" else "Çıktı ne olur?"
    if d["tur"] == "yorum":                                      # kod ustte, cevap altta
        boy = min(40, int(1660 / (mw * .6021)))
        alt_p = f'<div id="sor" class="p"><span>{ne}</span><b>{sayi}</b></div>' if soru else f'<div id="cev" class="p"><div class="bas">Cevap</div>{e(d["not"])}</div>'
        return f'{ust}<div id="genis"><div id="kod" class="p" style="font-size:{boy}px">{"".join(satir_html(d, sat, i) for i in hep)}</div>{alt_p}</div>{altb}'
    if N > 20 and soru:                                          # uzun kod: soruda iki sutun
        en = min(range(N // 2 - 4, N // 2 + 5), key=lambda b: (max(b, N - b) > 16, (max(map(len, ham[:b])) + max(map(len, ham[b:]))) * 16.86 + 188 > 1792, abs(b - N / 2)))
        w1, w2 = max(map(len, ham[:en])), max(map(len, ham[en:])); g1 = 86 + w1 * 16.86; g2 = 86 + w2 * 16.86
        if g1 + g2 + 16 > 1792: sikisik = True
        else: sikisik = False
        art = (1792 - 16 - g1 - g2) / 2
        s1, s2 = ("".join(satir_html(d, sat, i) for i in r) for r in (range(1, en + 1), range(en + 1, N + 1)))
        if not sikisik: return f'{ust}<div id="genis"><div id="kod" class="p dar iki" style="grid-template-columns:{g1 + art:.0f}px {g2 + art:.0f}px"><div>{s1}</div><div>{s2}</div></div><div id="sor" class="p"><span>{ne}</span><b>{sayi}</b></div></div>{altb}'
    W = max(1130, min(1320, math.ceil(118 + mw * 28 * .6021))); boy = min(40, int((W - 114) / (mw * .6021))); uzun = N > 13
    if uzun: boy = min(boy, max(28, int(784 / (min(N, 20) * 1.4))))
    elif N > 9: boy = min(boy, int(570 / (N * 1.5)))
    boy = max(28, boy); bas = 1
    if N > 20 and d["vurgu"] and max(d["vurgu"]) > 20: bas = N - 19
    son = N if soru else min(N, bas + 19)                        # iki sutuna sigmayan uzun kod: soruda tamami, sik satirla
    kod = "".join(satir_html(d, sat, i) for i in range(bas, son + 1)); sik = ";line-height:1.12" if soru and N > 20 else ""
    nt = "" if soru or not d["not"] else f'<div id="not" class="p">{e(d["not"])}</div>'
    sol_ek = nt if not uzun else ""; sag_ek = nt if uzun else ""
    if soru:
        buyuk = " style='font-size:44px;color:var(--yazi)'"
        if not uzun: sol_ek = f'<div id="not" class="p soru">{ne}</div>'
        sag = f'<div class="p" style="flex:1;display:flex;flex-direction:column;padding:24px 28px"><div class="bas"{buyuk if uzun else ""}>{ne if uzun else "Düşünme süresi"}</div><div id="say"{"" if d.get("sayi") else " class=bos"}>{sayi}</div></div>'
    elif d["tip"] == "hata":
        sag = f'<div id="hata" class="p"><div class="bas">Derleme hatası</div><pre>{e(d["mesaj"])}</pre><p>Program çalışmaz, ekrana hiçbir şey yazılmaz.</p></div>{sag_ek}'
    else:
        def hucre(k):
            v = d["deg"][k]
            if v and isinstance(v[0], list): return "".join("<div style='margin-bottom:8px'>" + "".join(f"<em>{e(str(x))}</em>" for x in r) + "</div>" for r in v)
            return "<div>" + "".join(f'<em class="{"v" if d["isaret"].get(k) == i else ""}">{e(str(x))}</em>' for i, x in enumerate(v)) + "</div>"
        tekil = [k for k in d["adlar"] if k not in d["diziler"]]; kis = " kis" if len(tekil) > 4 else ""; dg = ""
        for k in d["diziler"]:
            if k in d["deg"]: dg += f'<div class="dz"><p>{e(k)}</p>{hucre(k)}</div>'
        iki = [k for k in d["diziler"] if k in d["deg"] and isinstance(d["deg"][k][0], list)]
        if len(iki) > 1: dg = f'<div style="display:flex;gap:56px">{dg}</div>'
        if len(tekil) > 3 and iki: kis = " kis"
        for k in tekil: dg += f'<div class="d{kis} {"yok" if k not in d["deg"] else "yeni" if k in d["yeni"] else ""}"><span>{e(k[5:] if k.startswith("this.") and k[5:] not in d["deg"] else k)}</span><b>{e(str(d["deg"].get(k, "–")))}</b></div>'
        if len([k for k in d["diziler"] if k in d["deg"]]) > 2: dg = f'<div class="sikdz">{dg.replace(chr(34) + "d " , chr(34) + "d kis ")}</div>'
        yer = f' <span style="color:var(--vurgu)">{e(d["metot"])}</span>' if d["metot"] else ""
        deg = f'<div id="deg" class="p"><div class="bas">{"Değişkenler" if dg else "Çalışan metot"}{yer}</div>{dg}</div>' if d["tip"] == "iz" and (dg or d["metot"]) else ""
        cv = d["tip"] == "cevap"
        sag = f'{deg}{sag_ek if not cv else ""}<div id="cik" class="p{" cevap" if cv else ""}"><div class="bas">{"Çıktı" if cv else "Ekrana yazılan"}</div><pre style="font-size:40px;line-height:1.28">{e(d["cikti"]).replace(".", ".<wbr>")}</pre></div>{sag_ek if cv else ""}'
    if mw > 70 and N > 13:                                       # cok uzun satir: kod tam genislik, tablo ve cikti altta yan yana
        g = 13; v = d["vurgu"]; bas = 1 if not v or max(v) <= g else min(N - g + 1, max(1, max(v) - g + 2 if max(v) - min(v) > 6 else max(v) - g // 2))
        kod = "".join(satir_html(d, sat, i) for i in range(bas, bas + g))
        dg2 = sag.replace('<div id="deg" class="p">', '<div id="deg" class="p" style="flex:1.1">').replace('<div id="not" class="p">', '<div id="not" class="p" style="flex:1">')
        return (f'{ust}<div id="sol" style="width:1792px;height:554px"><div id="kod" class="p dar {sinif}" style="font-size:28px">{kod}</div></div>'
                f'<div id="sag" class="yan" style="left:64px;top:690px;width:1792px;height:258px;flex-direction:row">{dg2}</div>{altb}')
    return (f'{ust}<div id="sol" style="width:{W}px"><div id="kod" class="p {"dar " if uzun else ""}{sinif}" style="font-size:{boy}px{sik}">{kod}</div>{sol_ek}</div>'
            f'<div id="sag" style="left:{64 + W + 32}px;width:{1792 - W - 32}px">{sag}</div>{altb}')

def png_yolu(d, alt): return ONB / "png" / f"{h(SURUM, d, alt)}.png"
def ciz(paket):
    import io
    from playwright.sync_api import sync_playwright
    sorun = []
    with sync_playwright() as p:
        t = p.chromium.launch(); s = t.new_page(viewport={"width": 1920, "height": 1080}); s.goto((K / "sahne.html").as_uri())
        for d, a in paket:
            s.evaluate("async h=>{document.body.innerHTML=h;await document.fonts.ready}", govde(d, a))
            r, kod = s.evaluate("()=>[sigdir(),[...document.querySelectorAll('.st code')].map(e=>e.textContent).join('\\n')]")
            if d["tip"] == "konu":
                if d["mod"] == "resim" and not s.evaluate("async()=>{const i=document.querySelector('img');try{await i.decode()}catch(e){return false}return i.naturalWidth>0}"): r.append("resim yok")
                if d["mod"] == "kod" and kod not in d["metin"]: r.append("kod farkli")
            elif kod not in d["kod"] or (kod != d["kod"] and d["kod"].count("\n") < 20): r.append("ekrandaki kod json'dan farkli")
            if r: sorun.append(f"{d.get('etiket', 'soru')} {d.get('id') or d['no']} ({d['tip']}, satir {d.get('vurgu')}): {r}")
            yol = png_yolu(d, a); yol.parent.mkdir(parents=True, exist_ok=True); g = yol.with_suffix(".tmp.png"); ham = s.screenshot()
            try:
                from PIL import Image
                Image.open(io.BytesIO(ham)).convert("RGB").quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(g)
            except ImportError: g.write_bytes(ham)
            g.rename(yol)
            if r: yol.rename(yol.with_suffix(".sorunlu.png"))
        t.close()
    return sorun
def resimle(isler):
    eksik = {png_yolu(d, a): (d, a) for d, a in isler if not png_yolu(d, a).exists()}
    print(f"ekran: {len(isler)} durum, {len(eksik)} yeni resim", flush=True)
    if not eksik: return
    try: import pygments, playwright
    except ImportError: sys.exit("Yeni ekran resmi gerekiyor. Once: .venv/bin/pip install playwright pygments pillow && .venv/bin/playwright install chromium")
    from concurrent.futures import ProcessPoolExecutor
    l = list(eksik.values())
    with ProcessPoolExecutor(2) as p: sorun = [x for y in p.map(ciz, [l[i:i + 40] for i in range(0, len(l), 40)]) for x in y]
    if sorun: print("\n".join(sorun)); sys.exit(f"{len(sorun)} EKRAN SORUNU")

# ---------- ses ----------
class SesYok(Exception): pass
async def edge_hepsi(isler):
    import edge_tts
    kapi = asyncio.Semaphore(3); biten = 0
    async def bir(metin, yol):
        nonlocal biten
        async with kapi:
            for dn in range(5):
                try:
                    g = yol.with_suffix(".tmp"); await edge_tts.Communicate(metin, SES, rate=HIZ).save(str(g))
                    if g.stat().st_size < 500: raise RuntimeError("bos ses")
                    g.rename(yol); biten += 1
                    if biten % 50 == 0 or biten == len(isler): print(f"  ses {biten}/{len(isler)}", flush=True)
                    return
                except Exception as x:
                    if dn == 4: raise SesYok(f"{type(x).__name__}: {x}")
                    await asyncio.sleep(2 ** dn)
    await bir(*isler[0])                                        # sunucuya ulasilamiyorsa hemen anlasilsin
    son = await asyncio.gather(*(bir(m, y) for m, y in isler[1:]), return_exceptions=True)
    hata = [x for x in son if isinstance(x, BaseException)]
    if hata: sys.exit(f"{len(hata)} cumle alinamadi ({hata[0]}). Uretilenler sakli: ayni komutu tekrar calistir, kaldigi yerden devam eder.")
def say_sesi():
    if sys.platform != "darwin": raise SesYok("macOS degil")
    for l in calistir("say", "-v", "?").split("\n"):
        if "tr_TR" in l: return re.split(r"\s+tr_TR", l)[0].strip()
    raise SesYok("macOS'ta Turkce ses yuklu degil (Sistem Ayarlari > Erisilebilirlik > Seslendirilen Icerik)")
def seslendir(metinler, motor):
    kl = ONB / "ses"; kl.mkdir(parents=True, exist_ok=True); tek = list(dict.fromkeys(metinler))
    ad = {"edge": f"{SES}{HIZ}", "flite": "flite"}.get(motor) or "say:" + say_sesi()
    yol = {m: kl / f"{h(ad, m)}.{'aiff' if motor == 'say' else 'wav' if motor == 'flite' else 'mp3'}" for m in tek}
    eksik = [(m, y) for m, y in yol.items() if not y.exists()]; print(f"ses ({ad}): {len(tek)} cumle, {len(eksik)} yeni")
    if motor == "edge" and eksik: asyncio.run(edge_hepsi(eksik))
    for m, y in eksik if motor != "edge" else []:
        if motor == "say": calistir("say", "-v", ad[4:], "-o", y, m)
        else: calistir("ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "flite=text='" + re.sub(r"[^\w ,.]", " ", m) + "'", y)
    from concurrent.futures import ThreadPoolExecutor
    def hazirla(my):
        m, y = my; w = y.with_suffix(".n.wav")
        if not w.exists():
            kes = "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.03"; g = y.with_suffix(".t.wav")
            calistir("ffmpeg", "-y", "-loglevel", "error", "-i", y, "-af", f"{kes},areverse,{kes},areverse,loudnorm=I=-16:TP=-1.5:LRA=11,aresample={SR}", "-ac", 1, "-ar", SR, "-c:a", "pcm_s16le", g); g.rename(w)
        return m, (w, float(calistir("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", w)))
    print("  ses seviyesi esitleniyor ve sureler olculuyor...", flush=True)
    with ThreadPoolExecutor(os.cpu_count() or 4) as p: return dict(p.map(hazirla, yol.items()))

# ---------- birlestirme ----------
def zaman(t): ms = round(t * 1000); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("parca"); ap.add_argument("--ses", default="edge", choices=["edge", "say", "sessiz", "flite"]); a = ap.parse_args()
    for z in K.glob("onbellek_*.zip"):
        isr = ONB / f"{z.stem}_{z.stat().st_size}.acildi"
        if not isr.exists(): ONB.mkdir(exist_ok=True); zipfile.ZipFile(z).extractall(K); isr.touch()
    parca = {"dosya": a.parca}; ds = tum_durumlar(a.parca); motor = a.ses
    sozler = [okunus(s) for _, s in ds if s]
    if motor != "sessiz":
        try: sesler = seslendir(sozler, motor)
        except (SesYok, ImportError) as x:
            if motor != "edge": sys.exit(f"SES URETILEMEDI: {x}")
            print(f"\n!!! edge-tts calismadi ({x}). macOS 'say' sesine geciliyor.\n"); motor = "say"
            try: sesler = seslendir(sozler, motor)
            except SesYok as x2: sys.exit(f"SES URETILEMEDI: {x2}")
    gom = motor == "sessiz"; resimle([(d, gorunen(s) if gom and s else "") for d, s in ds])
    pcm, kare, srt, liste, t = bytearray(), 0, [], [], 0
    for d, s in ds:
        if s is None: sure = 1.0; ham = b""
        elif gom: sure = max(1.3, len(okunus(s)) / 15.5) + ARA; ham = b""
        else:
            w, olcu = sesler[okunus(s)]
            with wave.open(str(w)) as f: ham = f.readframes(f.getnframes())
            assert abs(len(ham) / 2 / SR - olcu) < .02; sure = olcu + ARA
        n = math.ceil(sure * FPS - 1e-6)
        if s: srt.append((kare / FPS, (kare + n) / FPS - (0.05 if gom else ARA * .6), gorunen(s)))
        ham = ham[:n * ORNEK * 2]; pcm += ham + bytes(n * ORNEK * 2 - len(ham)); liste.append((png_yolu(d, gorunen(s) if gom and s else ""), n)); kare += n
    ck = K / "cikti"; ck.mkdir(exist_ok=True); ad = parca["dosya"] + ("_sessiz_onizleme" if gom else "_TEST" if motor == "flite" else ""); gc = ONB / "gecici"; gc.mkdir(parents=True, exist_ok=True)
    with wave.open(str(gc / "ses.wav"), "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes(bytes(pcm))
    bl, sonno, k0 = [], None, 0
    for (d, _), (_, n) in zip(ds, liste):
        if (b := bolum_adi(d, sonno)) != sonno: bl.append([k0, 0, b]); sonno = b
        k0 += n; bl[-1][1] = k0
    with open(gc / "bolum.txt", "w", encoding="utf-8") as f:
        f.write(";FFMETADATA1\n")
        for b, s, t in bl: f.write(f"[CHAPTER]\nTIMEBASE=1/{FPS}\nSTART={b}\nEND={s}\ntitle=" + re.sub(r"([=;#\\])", r"\\\1", t) + "\n")
    if len(bl) > 3:
        with open(ck / f"{ad}_bolumler.txt", "w", encoding="utf-8") as f:
            for b, _, t in bl: f.write(f"{zaman(b / FPS)[:8]}  {t}\n")
    with open(gc / "liste.txt", "w", encoding="utf-8") as f:
        f.write("ffconcat version 1.0\n")
        for y, n in liste: f.write(f"file '{y}'\noption framerate {FPS}\nduration {n / FPS:.6f}\n")
        f.write(f"file '{liste[-1][0]}'\noption framerate {FPS}\n")
    print(f"video birlestiriliyor ({kare / FPS / 60:.0f} dk), biraz surer...", flush=True); g = ck / f"{ad}.tmp.mp4"
    calistir("ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", 0, "-i", gc / "liste.txt", "-i", gc / "ses.wav", "-i", gc / "bolum.txt", "-map", "0:v", "-map", "1:a", "-map_metadata", 2, "-map_chapters", 2,
             "-vf", f"scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,fps={FPS}", "-frames:v", kare, "-c:v", "libx264", "-preset", "ultrafast", "-crf", 18, "-tune", "stillimage", "-g", FPS * 5,
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", g)
    v = ck / f"{ad}.mp4"; g.replace(v)
    with open(ck / f"{ad}.srt", "w", encoding="utf-8") as f:
        for i, (b, s, m) in enumerate(srt, 1): f.write(f"{i}\n{zaman(b)} --> {zaman(s)}\n{m}\n\n")
    kontrol(v, kare, ds)

def kontrol(v, kare, ds):
    p = json.loads(calistir("ffprobe", "-v", "error", "-count_packets", "-show_streams", "-of", "json", v))["streams"]
    vs = next(x for x in p if x["codec_type"] == "video"); as_ = next(x for x in p if x["codec_type"] == "audio")
    fark = abs(float(vs["duration"]) - float(as_["duration"]))
    hata = []
    if (vs["width"], vs["height"], vs["codec_name"], vs["r_frame_rate"], as_["codec_name"]) != (1920, 1080, "h264", "30/1", "aac"): hata.append("bicim")
    if fark >= .2: hata.append(f"sure farki {fark:.3f}")
    if int(vs["nb_read_packets"]) != kare: hata.append(f"kare {vs['nb_read_packets']} != {kare}")
    j = json.load(open(K / "sorular.json", encoding="utf-8")); tumu = {n: {x["no"]: x for x in j[n]} for n in ("sorular", "uygulamalar")}
    for d, _ in ds:
        if d["tip"] == "konu": continue
        veri = tumu["uygulamalar" if d.get("etiket") else "sorular"]
        if d["kod"] != veri[d["no"]]["kod"] or (d["tip"] == "cevap" and d["cikti"] != veri[d["no"]]["cikti"]) or (d["tip"] == "hata" and d["mesaj"] != veri[d["no"]]["derleyici_mesaji"]): hata.append(f"soru {d['no']} json'dan farkli")
    nolar = sorted({d["no"] for d, _ in ds if d["tip"] != "konu"})
    if v.name.startswith("01_") and nolar != list(range(1, 140)): hata.append("eksik soru")
    if v.name.startswith("02_") and nolar != list(range(1, 24)): hata.append("eksik uygulama")
    s = float(vs["duration"]); print(f"{v.name}: {int(s // 60)} dk {s % 60:04.1f} sn, ses-goruntu farki {fark:.3f} sn, {len(nolar)} soru ({nolar[0]}-{nolar[-1]})")
    r = K / "RAPOR.md"
    if not hata and r.exists() and "_TEST" not in v.name:
        t = r.read_text(encoding="utf-8"); r.write_text(re.sub(rf"(<!--{re.escape(v.stem)}-->).*?(<!--/-->)", rf"\g<1>{int(s // 60)} dk {s % 60:.0f} sn\g<2>", t), encoding="utf-8")
    print("KONTROL:", "GECTI" if not hata else "KALDI " + "; ".join(hata)); sys.exit(bool(hata))
if __name__ == "__main__": main()
