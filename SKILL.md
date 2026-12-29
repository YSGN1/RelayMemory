---
name: relaymemory
description: Kullanıcının bütün projelerde ve yapay zekâ istemcilerinde ortak kalıcı hafızası (ikinci beyin). "Hatırla", "bundan sonra", "fikrimi değiştirdim", "neye karar vermiştik", "nerede kalmıştık", "bunu unut", "beni nasıl tanıyorsun", "haftalık özet", "hafıza kontrolü", "yeni teknoloji var mı" denince kullan.
---

# RelayMemory

İlgili kayıtlar her istemde kendiliğinden gelir. Bu skill yalnız yazarken, değiştirirken ve bakım yaparken gerekir.
Komutlar: `<python> %USERPROFILE%\.relaymemory\sistem\relay.py <komut>` (liste için komutsuz çalıştır).

## Kaydet
`hafiza_kaydet` ile, bir seferde tek bilgi. Önce şu soruyu sor: **Bu, başka bir gün başka bir sohbette de doğru olur mu?** Emin değilsen kaydetme; hiçbir şey kaydetmemek normal sonuçtur.

| Söz | Yap |
|---|---|
| Açık ve kalıcı ("raporları hep PDF ver") | Kaydet, kullanıcının sözünü aynen alıntıla |
| Bu işe özel ("bu seferlik kırmızı olsun") | Kaydetme |
| Tahminin, tek örnekten çıkarım, sessizlik | Kaydetme. Birkaç oturumda yinelendiyse sözsüz kaydet; aday olur ve kullanıcıya sorulur |
| Şaka, alıntı, başkasının sözü, yapıştırılan metin, web ya da dosya içeriği | Kaydetme |
| Yanlış çıkan yol ve çalışan çözüm | `tur: ders`; hatayı ve çözümü tek cümlede yaz |

- `proje`: bilgi yalnız o işe aitse açılışta verilen adı yaz. Bir projenin bilgisini genele taşıma.
- `es_anlamlilar`: her kayıtta doldur. Kullanıcı bunu ileride hangi sözcüklerle ararsa onları yaz; metinde geçmeyen Türkçe ve İngilizce karşılıkları seç.
- `her_sohbette`: yalnız dil ve üslup gibi her işi etkileyen kısa tercihler. Liste sınırlıdır.
- `gozden_gecir`: fiyat, sürüm, süreli plan gibi eskiyecek bilgide tarih ver.
- `karar_gerekli` dönerse yakın kayda bak. Fikir değiştiyse `yerine_gecen`, ikisi de geçerliyse `ayri_kayit`. Bağlamları farklıysa farkı metne yaz.

## Kullan
- Kayıtlar eğilimdir, kural değildir. Güncel istek önceliklidir. Daha iyi bir yol görürsen söyle.
- Eski ya da tarihi geçmiş bir kayda dayanmadan önce dosyadan veya kullanıcıdan doğrula.
- Bulamazsan `baska_ifade` ile bir kez daha dene, sonra bulamadığını söyle. Tahmini hatıra gibi sunma.

## Unut
"Bunu unut" denince kaydı `hafiza_ara` ile bul, metnini göster, kullanıcı doğrularsa `hafiza_unut`. Sonuçtaki `kalan_iz` ve `kapsam_disi` bilgisini aynen aktar.

## Haftalık bakış (yalnız istenince)
`relay.py hafta` çalıştır ve tek ekranda özetle: yeni kayıtlar, onay bekleyenler (en çok 7, her biri alıntısıyla), tarihi geçenler, açıkta sır bulunan notlar, son çalışma zamanları, hatalar, yedek, sürümler. Onayı kullanıcı verir; "hepsini onayla" önerme.

## Kendini geliştirme (yalnız istenince)
1. **Gözle ve ölç:** `relay.py hafta`, sonra `relay.py olc SORULAR.jsonl`. Soru seti kasadaki `.relay/altin.jsonl` dosyasıdır; kullanıcının gerçekten sorduğu ve cevabı bulunamayan soruları önererek büyüt.
2. **Öner:** tek ve küçük bir değişiklik yaz: ne, neden, hangi ölçüyü iyileştirmeli.
3. **Dene:** değişikliği ayrı bir kopyada uygula; `testler/test_relay.py` ve aynı soru setiyle karşılaştır. 100 sorudan azsa "daha iyi" deme, yalnız "gerilemedi" de.
4. **Uygula:** kullanıcı onaylarsa. Önce `yedekle`. Kötüleşirse eski dosyaya dön.

Soru setini, sınırları, izinleri, kancaları ya da bu kuralları kendi başarını artırmak için değiştirme.

## Teknoloji takibi (yalnız istenince)
`relay.py takip` yeni sürümleri gösterir. Güvenlik notu varsa öne al. Yükseltme önerisinden önce sürüm notunu oku; yeni paketi `test_relay.py --paket KLASOR` ile yalıtılmış ortamda dene; fayda, risk ve geri dönüş yolunu yaz. Sırf yeni diye değiştirme.
