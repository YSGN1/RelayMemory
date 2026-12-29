# RelayMemory

Windows üzerinde Codex, Claude Code, Gemini CLI, Cursor ve Antigravity arasında proje notlarını paylaşan yerel Python uygulaması. Kalıcı kayıtları ve aramayı [AvenoxBeyin](https://github.com/avenoxai/avenoxbeyin) yönetir. RelayMemory istemci kancalarını, MCP bağlantısını, proje bazlı hatırlamayı ve haftalık ölçümleri ekler.

## Kurulum

Python 3.11 veya üzeri gerekir. [AvenoxBeyin 3.41.1 sürümünü](https://github.com/avenoxai/avenoxbeyin/releases/tag/v3.41.1) indirin, yayımlanan SHA-256 özetiyle doğrulayın ve arşivi açın. Aşağıdaki yolu, manifest.json dosyasının bulunduğu klasörle değiştirin. PowerShell komutlarını depo kökünde çalıştırın.

```powershell
$paket = "C:\Tools\beyin-v3-3.41.1"
python kur.py sistem --paket $paket
python kur.py bagla --istemci codex --plan
python kur.py bagla --istemci codex
```

Birden fazla istemci seçmek için adlarını boşlukla ayırın. Desteklenen değerler `codex`, `claude`, `gemini`, `cursor` ve `antigravity`. İstemcinizde kanca veya MCP onayı istenirse yapılandırmayı inceleyin. Gemini CLI güvenilmeyen klasörlerde bağlantıyı kapatabilir. Cursor göreve özel bağlamı ilk araç sonucundan sonra alır.

## Kullanım ve gizlilik

Bir projede “Bu projede sürüm numaralarını tarih biçiminde tutmayı hatırla” gibi bir tercih belirtin. Aynı klasörü bağladığınız başka bir istemcide açıp tercihi sorun.

Varsayılan kasa kullanıcı profilindeki RelayMemory klasörüdür. Ayarlar, istem kayıtları, ölçümler ve yedekler .relaymemory altında tutulur. Bu klasörleri kaynak deposundan ayrı tutun. İlgili notlar, bağlı istemcinin modeline bağlam olarak iletilebilir. Gizli bilgiler için otomatik maskelemeye tek başına güvenmeyin.

```powershell
$uygulama = "$env:USERPROFILE\.relaymemory\sistem\relay.py"
python $uygulama hafta
python $uygulama verim
python $uygulama yedekle
python kur.py coz --istemci codex
```

Ölçümler istemcinin sağladığı olaylara bağlıdır. USD değerleri desteklenen modellerin referans fiyatlarıyla tahmin edilir. Başarı yüzdesi gözlenen test sonuçlarını gösterir. Dağıtım yedi kısa yerel rehber içerir.

## Test

Testler geçici kullanıcı dizinlerinde çalışır. Kurulum testi bilgisayarda bulunan istemci komutlarını da çağırabilir.

```powershell
python testler/test_relay.py --paket $paket
python testler/test_verim.py
python testler/test_clients.py $paket $env:TEMP
```

