"""Geçici evde keşif, bakım ve tarife testleri. Zamanlayıcıya kayıt yapmaz."""
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from test_relay import Ev

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import verim
import kur


def fiyatlar(root):
    verim.DB = root/"kayit/verim.sqlite"
    verim.DB.parent.mkdir()
    with sqlite3.connect(verim.DB) as db:
        db.execute("CREATE TABLE sonuc(t,kapsam,istemci,model,girdi,onbellek,cikti,usd,hata,basari,beceri)")
        db.execute("INSERT INTO sonuc(t,kapsam,istemci,model,usd) VALUES(?,?,?,?,?)",
                   (time.time(),"old","x","old",1))
        db.execute("INSERT INTO sonuc(t,kapsam,istemci,model,girdi,onbellek,cikti) VALUES(?,?,?,?,?,?,?)",
                   (time.time(),"old","x","gpt-6.2-sol",1000000,0,0))
    db.close()
    for n, rate in [(272000,8),(272001,16)]:
        assert verim.kullanim("gpt-6.3-astra",dict(input_tokens=n,output_tokens=0))[3]==n*rate/1e6
    assert verim.kullanim("claude-opus-5.6",dict(input_tokens=0,output_tokens=0,cache_read_input_tokens=1000000))[3]==.2
    assert verim.kullanim("claude-sonnet-5-6",dict(input_tokens=0,output_tokens=0,cache_creation_input_tokens=100,
        cache_creation={"ephemeral_1h_input_tokens":50}))[3]==325/1e6
    assert verim.kullanim("x",dict(cost_usd=-1)) is None
    assert verim.kullanim("x",dict(cost_usd=0))[3]==0
    (root/"fiyatlar.json").write_text('{"custom":[1,0.1,3,2,4]}')
    assert verim.kullanim("custom",dict(input_tokens=1000000,output_tokens=0))[3]==1
    with verim.baglan() as db:
        for model,u in [("gemini-4-neon",dict(promptTokenCount=1000000,candidatesTokenCount=0)),
                        ("x",dict(cost_usd=2)),("other",dict(input_tokens=10,output_tokens=10))]:
            verim.bitir(db,"project:topic","client",[],dict(model=model,usage=u))
    r=verim.maliyet(7)
    row=r["özet"][0]
    assert (row["bilinen_USD"],row["geçmiş_USD"],row["bildirilen_USD"],row["tahmini_USD"])==(6,1,2,3)
    assert row["geriye_dönük_tahmin_USD"]==4 and row["tahmin_dahil_USD"]==10
    with verim.baglan() as db:
        assert db.execute("SELECT usd FROM sonuc WHERE model='gpt-6.2-sol'").fetchone()==(None,)
    assert r["fiyatı_bilinmeyen"]==["other"]
    assert len(r["projeler"])==2


def rutin(root,paket):
    e=Ev(root,paket)
    e.env["PATH"]=str(e.ev)
    script=[sys.executable,e.gb/"sistem/kur.py"]
    def run(*args):
        r=e.calis([*script,*args])
        assert r.returncode==0,r.stderr
        return r.stdout
    with patch.object(kur.shutil,"which",return_value="test"):
        assert set(kur.tespit())==set(kur.hedefler())
    config=e.gb/"ayar.json"
    config.write_text(json.dumps(dict(kasa=str(e.kasa),takip=False)),encoding="utf8")
    assert "cursor" not in run("kesfet","--plan")
    (e.ev/".cursor/projects").mkdir(parents=True)
    path=e.ev/".cursor/hooks.json"
    path.write_text('{"version":1,"hooks":{"stop":[{"command":"demo"}]}}')
    assert "cursor" in run("kesfet")
    old=path.read_bytes()
    assert "yapılandırılmış" in run("kesfet") and path.read_bytes()==old
    run("coz","--istemci","cursor")
    assert "hariç" in run("kesfet") and json.loads(path.read_bytes())["hooks"]["stop"]==[{"command":"demo"}]
    run("rutin")
    rapor=e.gb/"kayit/haftalik.json"
    assert json.loads(rapor.read_bytes())["rehberler"]["doğrulanan"]==7
    t=rapor.stat().st_mtime_ns
    run("rutin")
    assert t==rapor.stat().st_mtime_ns


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=sys.argv[2]) as tmp:
        fiyatlar(Path(tmp))
        rutin(tmp,Path(sys.argv[1]).resolve())
    print("OK")
