import tempfile,json,sys
from pathlib import Path
from test_relay import Ev
with tempfile.TemporaryDirectory(dir=sys.argv[2]) as tmp:
    e=Ev(tmp,Path(sys.argv[1]).resolve())
    kur=[sys.executable,e.gb/"sistem/kur.py"]
    for _ in range(2):
        r=e.calis([*kur,"bagla","--istemci","gemini","cursor"])
        assert not r.returncode,r.stderr
    def config(f):
        return json.loads((e.ev/f).read_text(encoding="utf8"))
    assert len(config(".cursor/hooks.json")["hooks"]["postToolUse"])==1
    assert len(config(".gemini/settings.json")["hooks"]["BeforeAgent"])==1
    sid="abc12345-1234"
    p=e.ev/".gemini/tmp/test/chats/session-test-abc12345.jsonl"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(dict(sessionId=sid))+"\n")
    for client in ["gemini","cursor"]:
        inp=dict(session_id=sid,cwd=str(e.b),transcript_path=str(p)) if client=="gemini" else dict(conversation_id=sid,workspace_roots=[str(e.b)])
        def hook(event,**kw):
            r=e.relay("kanca",client,event,girdi=json.dumps(dict(inp,**kw)))
            assert not r.returncode,r.stderr
            return json.loads(r.stdout or "{}")
        assert "RelayMemory" in str(hook("acilis"))
        first=hook("istem",prompt="PostgreSQL sorgusunu kontrol et")
        if client=="cursor":
            assert first["continue"]
            assert "supabase-postgres" in hook("arac",tool_input={"path":"/skills/code-review/SKILL.md"},tool_output="name: code-review")["additional_context"]
            assert not hook("arac",tool_output='{"stdout":"4 passed"}')
            hook("olcum",model="cursor")
        else:
            assert "supabase-postgres" in first["hookSpecificOutput"]["additionalContext"]
            with p.open("a") as f:
                for _ in range(2):
                    f.write(json.dumps(dict(type="gemini",id="msg",model="gemini-test",tokens=dict(input=20,output=4,cached=5,thoughts=2)))+"\n")
            hook("bitis")
    report=json.loads(e.relay("verim").stdout)
    assert report["test_başarısı"][0]["yüzde"]==100,report
    assert any(x["giriş"]==20 and x["çıkış"]==6 for x in report["son_7_gün"]),report
    assert not e.calis([*kur,"coz","--istemci","gemini","cursor"]).returncode
    assert not config(".cursor/hooks.json").get("hooks") and not config(".gemini/settings.json")
    print("OK Gemini CLI + Cursor")

