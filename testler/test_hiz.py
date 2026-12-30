"""Yalıtılmış doğruluk ve hız kontrolleri."""
from pathlib import Path
import json
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import relay as g
import verim

def test(kok):
    g.EV = kok
    g.KAYIT = kok/"kayit"
    verim.DB = g.KAYIT/"verim.sqlite"
    kasa = kok/"kasa"
    kasa.mkdir()
    g.yaz(kok/"ayar.json",json.dumps({"kasa":str(kasa)}))
    iz = g.dizin_izi()
    (kasa/"örnek.md").write_text("örnek",encoding="utf8")
    assert g.dizin_izi()!=iz
    for s in ("a"*8191,"ç"*5000,"üçüncü"):
        g.ekle("istem.jsonl",{"soz":s})
    assert list(g.sondan_istemler())==list(reversed(g.satirlar("istem.jsonl")))
    kayit = {"id":"x","text":"ilk sürüm","source":"deneme.md"}
    with patch.object(g,"istem_ara",return_value=[kayit]):
        def sor(c):
            return g.istem(c,"aynı","deneme","hangi sürüm var")[0]
        assert "ilk sürüm" in sor("claude")
        assert not sor("claude")
        assert "ilk sürüm" in sor("codex")
        kayit["text"]="yeni sürüm"
        assert "yeni sürüm" in sor("codex")
    def rehber(sid):
        return g.secici_rehber("Postgres",("codex",{},sid,"test"))
    assert "SKILL.md" in rehber("a")
    assert "önceki yol" in rehber("a")
    assert "SKILL.md" in rehber("b")
    with patch.object(g,"rehber_ozeti",return_value="invalid"):
        assert not rehber("a")
    with patch.object(time,"time",return_value=time.time()+181):
        assert "SKILL.md" in rehber("a")
    assert g.durum()["aktif"]
    print("OK")

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp))

