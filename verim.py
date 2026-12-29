"""Yerel ölçüm. İstemler, cevaplar ve komutlar veritabanına yazılmaz."""
import contextlib
import hashlib
import json
import math
import os
import re
import sqlite3
import statistics
import time
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "kayit" / "verim.sqlite"
DERS = {
    "eksik": "Önce çalışma dizinini ve bağımlılık yollarını doğrula.",
    "izin": "Önce gerekli dosya erişimini doğrula.",
    "zaman": "Önce zaman aşımına uğrayan adımı izole et.",
    "test": "Önce başarısız testi tek başına yeniden üret.",
}
HATALAR = {"eksik": r"ModuleNotFoundError|ENOENT|FileNotFoundError|Cannot find module",
           "izin": r"PermissionError|Access is denied|EACCES",
           "zaman": r"TimeoutError|timed out|ETIMEDOUT"}
TEST = re.compile(r"\b[1-9]\d* failed\b|^FAIL(?:ED)?\s+[\w./]", re.I | re.M)
BASARI = re.compile(r"\b[1-9]\d* passed\b|Ran \d+ tests?.{0,80}\bOK\b|^GEÇTİ ", re.M | re.S)
SKILL = re.compile(r"(?:[/\\]skills[/\\]|[/\\]secici[/\\][\da-f]+[/\\])([\w-]{1,70})[/\\]SKILL\.md\b", re.I)

def kimlik(s):
    return hashlib.sha256(s.encode()).hexdigest()[:24]

@contextlib.contextmanager
def baglan():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(DB, timeout=0.25)) as db, db:
        # İlk kurulumda şemayı tek işlemde oluştur. Eski dosyalar yerinde yükseltilir.
        if db.execute("PRAGMA user_version").fetchone()[0] < 2:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS acik(id PRIMARY KEY, konum, dosya, kapsam)")
            db.execute("CREATE TABLE IF NOT EXISTS sonuc(t, kapsam, istemci, model, girdi, onbellek, cikti, usd, hata, basari, beceri)")
            db.execute("CREATE INDEX IF NOT EXISTS konu ON sonuc(kapsam,t)")
            db.execute("CREATE TABLE IF NOT EXISTS olcum(t, kapsam, ad, deger, gerileme)")
            db.execute("CREATE INDEX IF NOT EXISTS test ON olcum(kapsam,ad,t)")
            db.execute("CREATE TABLE IF NOT EXISTS ara(id PRIMARY KEY, mesaj, veri, t)")
            alanlar = {row[1] for row in db.execute("PRAGMA table_info(sonuc)")}
            for ad in ("kaynak","yazma","giris_usd","cikis_usd"):
                if ad not in alanlar:
                    db.execute("ALTER TABLE sonuc ADD COLUMN " + ad)
            db.execute("UPDATE sonuc SET kaynak='eski' WHERE kaynak IS NULL")
            db.execute("CREATE INDEX IF NOT EXISTS tarih ON sonuc(t)")
            db.execute("PRAGMA user_version=2")
            db.commit()
        yield db

def dosya(istemci, v, sid):
    home = Path.home()
    if istemci == "codex":
        kok = Path(os.environ.get("CODEX_HOME") or home / ".codex") / "sessions"
    elif istemci == "cursor":
        kok = home / ".cursor" / "projects"
    elif istemci == "claude":
        kok = Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude") / "projects"
    else:
        kok = home / ".gemini"
    yol = v.get("transcript_path") or v.get("transcriptPath")
    if not yol and istemci == "codex" and re.fullmatch(r"[\da-f-]{36}", sid):
        yol = max(kok.glob("*/*/*/rollout-*" + sid + "*.jsonl"), key=lambda p:p.stat().st_mtime, default=None)
    if not yol or str(yol).startswith(("\\\\", "//")):
        return None
    p = Path(yol).resolve()
    if istemci == "gemini":
        if (p.is_relative_to((kok/"tmp").resolve()) and p.parent.name=="chats"
                and p.suffix==".jsonl" and p.is_file() and sid[:8] in p.stem):
            with p.open("rb") as f:
                if json.loads(f.readline(65536)).get("sessionId")==sid:
                    return p
        return None
    if p.is_relative_to(kok.resolve()) and p.suffix == ".jsonl" and sid in p.parts + (p.stem,) and p.is_file():
        return p
    if istemci == "codex" and p.is_relative_to(kok.resolve()) and sid in p.name and p.suffix == ".jsonl" and p.is_file():
        return p

# Standart metin API fiyatları, USD / milyon token.
# Sıra: giriş, önbellek okuma, çıkış, kısa yazma, uzun yazma.
TARIH = "2026-12-29"
FIYAT = {
    "gpt-6.3-astra": (8, .4, 40, 10, 20),
    "gpt-6.2-sol": (2, .1, 10, 2.5, 5),
    "gpt-6.1-terra": (1, .05, 5, 1.25, 2.5),
    "gpt-6-luna": (.1, .01, .5, .125, .25),
    "claude-opus-5-6": (4, .2, 20, 5, 8),
    "claude-sonnet-5-6": (2, .1, 10, 2.5, 4),
    "claude-sonnet-5-5": (2, .1, 10, 2.5, 4),
    "claude-fable-5-2": (8, .2, 40, 10, 16),
    "claude-haiku-4-5": (1, .1, 5, 1.25, 2),
    "gemini-4-carbon": (4, .2, 20, None, None),
    "gemini-4-neon": (3, .15, 15, None, None),
}


def sayi(n):
    return type(n) in (float, int) and 0 <= n < 10**12 and math.isfinite(n)


def tarife(model, toplam):
    ad = str(model).lower().removeprefix("models/")
    ad = re.sub(r"-20\d{2}-?\d{2}-?\d{2}$", "", ad)
    if ad.startswith("claude-"):
        ad = ad.replace(".", "-")
    yerel = DB.parent.parent / "fiyatlar.json"
    if yerel.is_file():
        try:
            fiyat = json.loads(yerel.read_text("utf-8-sig")).get(ad)
            if fiyat is not None:
                if isinstance(fiyat, list) and len(fiyat) == 5 and all(map(sayi, fiyat)):
                    return fiyat, "yerel"
                return None, "geçersiz"
        except (OSError, ValueError, AttributeError):
            return None, "geçersiz"
    fiyat = FIYAT.get(ad)
    if fiyat and ad.startswith("gpt-") and toplam > 272000:
        a, b, c, d, e = fiyat
        fiyat = (a*2, b*2, c*1.5, d*2, e*2)
    return fiyat, TARIH


def hesap(model, u):
    if not isinstance(u, dict):
        return None
    usd = u.get("cost_usd")
    bildirilen = usd if sayi(usd) else None
    a = u.get("input_tokens", u.get("inputTokens", u.get("promptTokenCount",u.get("prompt_tokens"))))
    b = u.get("output_tokens", u.get("outputTokens", u.get("candidatesTokenCount",u.get("completion_tokens"))))
    if a is None or b is None:
        return (None,None,None,bildirilen,"bildirilen",None,None,None) if bildirilen is not None else None
    detay = u.get("input_tokens_details") or u.get("prompt_tokens_details") or {}
    cache = u.get("cache_creation") or {}
    if not isinstance(detay,dict) or not isinstance(cache,dict):
        return None
    c = u.get("cached_input_tokens", u.get("cachedContentTokenCount",detay.get("cached_tokens",0)))
    read = u.get("cache_read_input_tokens",0)
    write = u.get("cache_creation_input_tokens",0)
    included = u.get("cache_write_input_tokens",detay.get("cache_write_tokens",0))
    uzun = cache.get("ephemeral_1h_input_tokens",0)
    thought = u.get("thoughtsTokenCount",0)
    if not all(type(n) is int and 0 <= n < 10**10 for n in (a,b,c,read,write,included,uzun,thought)):
        return None
    if c+included>a or uzun>write:
        return None
    tokens = (a+read+write,c+read,b+thought)
    if bildirilen is not None:
        return (*tokens,bildirilen,"bildirilen",write+included,None,None)
    fiyat, kaynak = tarife(model,tokens[0])
    if not fiyat or (write+included and fiyat[3] is None):
        return (*tokens,None,"bilinmiyor",write+included,None,None)
    x, y, z, kisa, saat = fiyat
    giris = ((a-c-included)*x + (c+read)*y + (write+included-uzun)*(kisa or 0) + uzun*(saat or 0))/1e6
    cikis = (b+thought)*z/1e6
    return (*tokens,giris+cikis,kaynak,write+included,giris,cikis)


def kullanim(model, u):
    detay = hesap(model,u)
    return detay[:4] if detay else None


def maliyet(gun=30):
    gun = int(gun)
    if not 1 <= gun <= 3650:
        raise ValueError("1–3650 gün seçin")
    basla = time.time()-gun*86400
    with baglan() as db:
        # Eski satırlarda yazma kırılımı yok. Yalnızca standart GPT metin
        # tahminlerini geçici tabloda tut, ilk ölçümü değiştirme.
        db.execute("CREATE TEMP TABLE eski_fiyat(id INTEGER PRIMARY KEY, tutar REAL)")
        for rid, model, giris, okuma, cikis in db.execute(
                """SELECT rowid,model,girdi,onbellek,cikti FROM sonuc
                WHERE t>=? AND kaynak='eski' AND usd IS NULL AND girdi IS NOT NULL
                AND model LIKE 'gpt-%'""",(basla,)):
            veri = hesap(model,dict(input_tokens=giris,cached_input_tokens=okuma,output_tokens=cikis))
            if veri and veri[3] is not None:
                db.execute("INSERT INTO eski_fiyat VALUES(?,?)",(rid,veri[3]))
        def grupla(alanlar, etiket):
            # Alanlar yalnızca aşağıdaki sabit rapor tanımlarından gelir.
            query = f"""SELECT {alanlar}, count(*) kayıt, sum(girdi) giriş,
                sum(onbellek) önbellek_okuma, sum(yazma) önbellek_yazma,
                sum(cikti) çıkış, sum(girdi IS NULL) ölçülemeyen,
                sum(usd IS NULL AND tutar IS NULL) fiyatsız, round(sum(usd),8) bilinen_USD,
                round(sum(tutar),8) geriye_dönük_tahmin_USD,
                round(sum(coalesce(usd,tutar)),8) tahmin_dahil_USD,
                round(sum(CASE WHEN kaynak='bildirilen' THEN usd END),8) bildirilen_USD,
                round(sum(CASE WHEN kaynak NOT IN ('bildirilen','eski') THEN usd END),8) tahmini_USD,
                round(sum(CASE WHEN kaynak='eski' THEN usd END),8) geçmiş_USD,
                round(sum(giris_usd),8) tahmini_giriş_USD,
                round(sum(cikis_usd),8) tahmini_çıkış_USD
                FROM sonuc LEFT JOIN eski_fiyat ON sonuc.rowid=eski_fiyat.id WHERE t>=? GROUP BY {alanlar} ORDER BY 1"""
            cur = db.execute(query,(basla,))
            alan = [c[0] for c in cur.description]
            alan[0] = etiket
            return [dict(zip(alan,r)) for r in cur]
        return {"gün":gun, "standart_tarife":TARIH,"özet":grupla("'USD'","birim"),
                "günlük":grupla("date(t,'unixepoch','localtime')","tarih"),
                "modeller":grupla("istemci,model","istemci"),
                "projeler":grupla("substr(kapsam,1,12)","proje_kodu"),
                "fiyatı_bilinmeyen":[r[0] for r in db.execute(
                    "SELECT DISTINCT model FROM sonuc WHERE t>=? AND girdi IS NOT NULL AND usd IS NULL AND rowid NOT IN (SELECT id FROM eski_fiyat)",(basla,))]}



def satirlar(p, konum):
    if not p or konum < 0 or p.stat().st_size-konum > 24*1024**2:
        return
    with p.open("rb") as f:
        f.seek(konum)
        for line in f:
            if len(line) < 4000000:
                with contextlib.suppress(ValueError):
                    yield json.loads(line)

def incele(rows, v):
    kullanimlar, araclar, olcumler = {}, {}, {}
    sonuc = hata = beceri = None
    testler = {}
    model = v.get("model") or v.get("modelName") or "?"
    for i,row in enumerate(rows):
        if not isinstance(row,dict):
            continue
        a = row.get("payload") or row
        if not isinstance(a,dict):
            continue
        tip = a.get("type")
        msg = a.get("message") if isinstance(a.get("message"),dict) else a
        model = msg.get("model") or model
        u = msg.get("usage") or msg.get("usageMetadata")
        if isinstance(u,dict) and tip not in ("user","token_count") and isinstance(model,str):
            data = hesap(model,u)
            if data:
                kullanimlar[a.get("response_id") or msg.get("id") or i] = (model,data)
        parcalar = msg.get("content",[])
        for item in ([a] + (parcalar if isinstance(parcalar,list) else [])):
            if not isinstance(item,dict):
                continue
            kind = item.get("type")
            key = item.get("call_id") or item.get("tool_use_id") or item.get("id")
            if kind in ("function_call","custom_tool_call","tool_use"):
                cmd = str(item.get("input") or item.get("arguments"))[:5000].replace("\\\\","\\")
                if re.search(r"\bpytest\b",cmd):
                    testler[key] = kimlik(cmd)[:10]
                matches = SKILL.findall(cmd)
                if len(matches)==1 and len(cmd)<1000:
                    araclar[key] = matches[0]
            if kind not in ("function_call_output","custom_tool_call_output","tool_result","toolResult"):
                continue
            raw = item.get("output") or item.get("content") or item.get("result") or ""
            if isinstance(raw,list):
                raw = "\n".join(str(x.get("text","")) for x in raw if isinstance(x,dict))
            out = str(raw)[:60000]
            fail = item.get("is_error") or re.search(r"exit(?:ed with)? code [1-9]|Error:|Exception:",out,re.I)
            if key in araclar and not fail and re.search(r"(?i)\b(?:description|name):",out):
                beceri = araclar[key]
                sonuc = None
            if fail:
                for k,pattern in HATALAR.items():
                    if re.search(pattern,out,re.I):
                        hata = k
                        break
            if TEST.search(re.sub(r"\b0 failed\b","",out)):
                sonuc = 0
                hata = hata or "test"
            elif BASARI.search(out) and not fail:
                sonuc = 1
            for ad,val in re.findall(r"(?m)^GB_METRIC ([a-zA-Z0-9_.-]{1,64}_(?:ms|mb|fps|score)) ([0-9.]{1,20})\s*$",out):
                with contextlib.suppress(ValueError):
                    olcumler[ad] = float(val)
            if key not in testler or fail:
                continue
            for n,s in re.findall(r"(\d+) passed in ([\d.]+)s\b",out):
                with contextlib.suppress(ValueError):
                    olcumler["pytest_"+testler[key]+"_"+n+"_ms"] = 1000*float(s)
    if not kullanimlar:
        data = hesap(model,v.get("usage") or v.get("usageMetadata") or v)
        if data:
            kullanimlar[0] = (model,data)
    return list(kullanimlar.values()),model,hata,sonuc,beceri,olcumler




def puanlar(db, kapsam):
    rows = db.execute("""SELECT beceri,sum(basari),count(*) FROM
        (SELECT beceri,basari FROM sonuc WHERE kapsam=? AND beceri IS NOT NULL
        AND basari IS NOT NULL ORDER BY t DESC LIMIT 100) GROUP BY beceri""",(kapsam,))
    return {ad:(n,(ok+1)/(n+2)) for ad,ok,n in rows}

def ipucu(db, kapsam, aday):
    if kapsam.endswith(":genel"):
        return ""
    rows = db.execute("SELECT hata,basari FROM sonuc WHERE kapsam=? ORDER BY t DESC LIMIT 10",(kapsam,)).fetchall()
    mesaj = ""
    for k in DERS:
        if sum(h==k for h,_ in rows)>=2 and rows[0][1]!=1:
            mesaj = DERS[k]
            break
    son = db.execute("""SELECT ad FROM olcum WHERE kapsam=? AND gerileme=1 AND t>?
        AND t=(SELECT max(t) FROM olcum x WHERE x.kapsam=olcum.kapsam AND x.ad=olcum.ad)
        ORDER BY t DESC LIMIT 1""",(kapsam,time.time()-604800)).fetchone()
    if son:
        mesaj = f"{son[0]} geriledi. Aynı koşullarda yeniden ölç ve doğrulamadan tamamlandı sayma."
    if len(aday)>1:
        puan = puanlar(db,kapsam)
        if all(puan.get(a,(0,))[0]>=3 for a in aday):
            aday.sort(key=lambda a:puan[a][1],reverse=True)
    return mesaj

def cursor_arac(v,sid):
    """Keep only derived signals; hand over pending context once."""
    key = kimlik("cursor:"+sid)
    with baglan() as db:
        row = db.execute("SELECT mesaj,veri FROM ara WHERE id=?",(key,)).fetchone()
        if not row:
            return ""
        mesaj, data = row
        old = json.loads(data)
        raw = v.get("tool_output") or v.get("error_message") or v.get("error") or ""
        if isinstance(raw,str):
            with contextlib.suppress(ValueError):
                raw = json.loads(raw)
        if isinstance(raw,dict):
            raw = "\n".join(str(raw.get(k,"")) for k in ("stdout","stderr","content","text","output","message"))
        rows = [{"type":"tool_use","id":"x","input":v.get("tool_input")},
                {"type":"tool_result","tool_use_id":"x","content":str(raw),
                 "is_error":v.get("hook_event_name")=="postToolUseFailure"}]
        _,_,hata,ok,skill,olcum = incele(rows,v)
        if skill:
            old["skill"]=skill
            old.pop("ok",None)
        if ok is not None:
            old["ok"]=ok
        if hata:
            old["hata"]=hata
        old.setdefault("olcum",{}).update(olcum)
        db.execute("UPDATE ara SET mesaj='',veri=? WHERE id=?",(json.dumps(old),key))
        return mesaj

def gemini_satirlar(rows):
    gorulen = set()
    for row in rows:
        if row.get("type")=="gemini":
            t = row.get("tokens")
            if t and "input" in t and "output" in t:
                row["usage"] = {"input_tokens":t["input"]+t.get("tool",0),
                                "output_tokens":t["output"]+t.get("thoughts",0),
                                "cached_input_tokens":t.get("cached",0)}
            for tool in row.get("toolCalls") or []:
                key=tool.get("id")
                if not key or key in gorulen or tool.get("status") not in ("success","error"):
                    continue
                gorulen.add(key)
                yield {"type":"tool_use","id":key,"input":tool.get("args")}
                yield {"type":"tool_result","tool_use_id":key,"is_error":tool["status"]=="error",
                       "content":str(tool.get("resultDisplay") or tool.get("result") or "")}
        yield row




def bitir(db, kapsam, istemci, rows, v, ara=None):
    tum, model, hata, ok, beceri, olcum = incele(rows,v)
    if ara:
        hata = ara.get("hata",hata)
        ok = ara.get("ok",ok)
        beceri = ara.get("skill",beceri)
        olcum.update(ara.get("olcum",{}))
    an = time.time()
    for ad,val in olcum.items():
        once = [x[0] for x in db.execute("SELECT deger FROM olcum WHERE kapsam=? AND ad=? AND gerileme=0 ORDER BY t DESC LIMIT 5",(kapsam,ad))]
        dusus = False
        if len(once)>=3:
            baz = statistics.median(once)
            dusus = val < baz*.9 if ad.endswith(("_score","_fps")) else val > baz*1.1
        db.execute("INSERT INTO olcum VALUES(?,?,?,?,?)",(an,kapsam,ad,val,int(dusus)))
        if dusus:
            ok = 0
    for i,(m,data) in enumerate(tum or [(model,(None,)*8)]):
        if not isinstance(m,str) or not re.fullmatch(r"[\w./:-]{1,100}",m):
            m = "?"
        db.execute("""INSERT INTO sonuc
                   (t,kapsam,istemci,model,girdi,onbellek,cikti,usd,kaynak,yazma,giris_usd,cikis_usd,hata,basari,beceri)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (an,kapsam,istemci,m,*data,*((hata,ok,beceri) if not i else (None,None,None))))

def konu(v):
    soz = str(v.get("prompt") or v.get("lastUserInput") or "")[:1500].lower()
    for ad, desen in (("test",r"\btest|pytest|benchmark"), ("derleme",r"\bbuild|derle"),
                      ("hata",r"\bhata|debug|bug fix"), ("optimizasyon",r"optimi|hızlandır|performans")):
        if re.search(desen,soz):
            return ad
    return "genel"


def olay(istemci,v,sid,proje,aday=None):
    if not sid or len(sid)>160:
        return ""
    key = kimlik(istemci+":"+sid)
    p = dosya(istemci,v,sid)
    with baglan() as db:
        if aday is not None:
            kapsam = kimlik(str(proje)+"|"+str(v.get("cwd") or (v.get("workspacePaths") or [""])[0]))+":"+("+".join(sorted(aday)) or konu(v))
            db.execute("INSERT OR REPLACE INTO acik VALUES(?,?,?,?)",
                       (key,p.stat().st_size if p else -1,kimlik(str(p)),kapsam))
            return ipucu(db,kapsam,aday)
        row = db.execute("DELETE FROM acik WHERE id=? RETURNING konum,dosya,kapsam",(key,)).fetchone()
        if row:
            pos, yol, kapsam = row
            rows = satirlar(p,pos if yol==kimlik(str(p)) else -1)
            ara = None
            if istemci=="cursor":
                sonuc = db.execute("DELETE FROM ara WHERE id=? RETURNING veri",(key,)).fetchone()
                if sonuc:
                    ara=json.loads(sonuc[0])
            if istemci=="gemini":
                rows=gemini_satirlar(rows)
            bitir(db,kapsam,istemci,rows,v,ara)
    return ""

def rapor():
    with baglan() as db:
        since = time.time()-604800
        toplam = db.execute("""SELECT istemci,model,sum(girdi),sum(onbellek),sum(cikti),
          round(sum(usd),6),sum(girdi IS NULL),sum(usd IS NULL) FROM sonuc WHERE t>=? GROUP BY istemci,model""",(since,))
        alanlar = "istemci model giriş önbellek_dahil çıkış bilinen_USD ölçülemeyen_tur fiyatsız_kayıt".split()
        sonuc = [dict(zip(alanlar,r)) for r in toplam]
        puan = db.execute("""SELECT beceri,count(*),round(avg(basari)*100,1) FROM sonuc
          WHERE t>=? AND beceri IS NOT NULL AND basari IS NOT NULL GROUP BY beceri""",(since,))
        return {"son_7_gün":sonuc,"test_başarısı":[dict(zip(("skill","örnek","yüzde"),r)) for r in puan],
                "hata":dict(db.execute("SELECT hata,count(*) FROM sonuc WHERE t>=? AND hata IS NOT NULL GROUP BY hata",(since,))),
                "gerileme":list(db.execute("SELECT ad,deger FROM olcum WHERE t>=? AND gerileme=1 ORDER BY t DESC LIMIT 10",(since,)))}

