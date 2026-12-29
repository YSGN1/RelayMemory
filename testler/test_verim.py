import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import verim as m
import relay

def kontrol():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        m.DB=root/"test.sqlite"
        p=root/"transcript.jsonl"
        p.touch()
        with patch.object(m,"dosya",return_value=p):
            for agent in ("codex","claude","antigravity"):
                v={"cwd":tmp,"model":"gpt-6.3-astra","usage":{"input_tokens":100,"cached_input_tokens":50,"output_tokens":10}}
                for i in range(4):
                    m.olay(agent,v,agent,"test",["code-review"])
                    with p.open("a") as f:
                        for a in [{"type":"tool_use","id":"x","input":"/skills/code-review/SKILL.md"},
                                  {"type":"tool_result","tool_use_id":"x","content":"name: code-review"},
                                  {"type":"tool_result","content":"2 passed\nGB_METRIC api_ms "+str(150 if i==3 else 100)}]:
                            f.write(json.dumps(a)+"\n")
                    m.olay(agent,v,agent,"test")
                    m.olay(agent,v,agent,"test")
                assert "geriledi" in m.olay(agent,v,agent,"test",["code-review"])
                v["cwd"]+=agent
                assert not m.olay(agent,v,agent,"test",["code-review"])
                tmp+=agent
        r=m.rapor()
        assert len(r["gerileme"])==3 and r["test_başarısı"][0]["örnek"]==12
        assert all(x["giriş"]==400 and x["bilinen_USD"]==.00328 for x in r["son_7_gün"])
        with m.baglan() as db:
            for _ in range(2):
                m.bitir(db,"test","claude",[{"type":"tool_result","content":"ModuleNotFoundError: secret"}],{})
            assert "bağımlılık" in m.ipucu(db,"test",["code-review"])
            assert not m.ipucu(db,"other",["code-review"])
            for name,ok in (("a",0),("b",1)):
                for i in range(3):
                    db.execute("INSERT INTO sonuc(t,kapsam,beceri,basari) VALUES(?,?,?,?)",(i,"group",name,ok))
            a=["a","b"]
            m.ipucu(db,"group",a)
            assert a==["b","a"]
        assert b"secret" not in m.DB.read_bytes()
        assert m.kullanim("?",{}) is None
        assert m.kullanim("?",{"input_tokens":3,"output_tokens":2})[-1] is None
        assert m.kullanim("claude-opus-5-6",dict(input_tokens=2,output_tokens=3,cache_read_input_tokens=8))[:3]==(10,8,3)
        assert m.kullanim("gemini",dict(promptTokenCount=20,candidatesTokenCount=2,thoughtsTokenCount=4))[:3]==(20,0,6)
        row={"type":"token_usage_record","model":"x","response_id":"a","usage":{"input_tokens":12,"output_tokens":8}}
        assert len(m.incele([row,row],{})[0])==1
        assert not relay.secici_rehber("merhaba")
        print("OK")
if __name__=="__main__":
    kontrol()

