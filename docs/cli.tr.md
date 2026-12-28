---
title: CLI başvurusu
eyebrow: Başvuru
subtitle: On iki komut - oku init, build, clean, pack, spec, done, vendor, verify, migrate, check, serve, preview. Çoğu zaman CLI'nin varlığını unutacak şekilde tasarlandı.
date: 2026-05-18
order: 50
summary: oku init / build / clean / pack / spec / done / vendor / verify / migrate / check / serve / preview — her birinin ne yaptığı.
---

> [!TLDR]
> init, içinde bulunduğunuz dizini belge kökü olarak hazırlar: _oku sembolik bağı + index.html giriş taslağı. build tek amaçlı iki ağaç üretir — dist/standalone/ ve dist/site/ (manifesto + llms.txt + Pagefind ile). clean dist/ dizinini siler. migrate sayfa-JSON kaynaklarını v3 markdown'a çevirir. check her sayfayı denetler. serve yerel bir HTTP sunucusu çalıştırır ve manifestoyu, llms.txt'yi ve kit.json'u bellekte üretir — kaynak dizinleri tek giriş taslağı dışında temiz kalır. preview bir sayfayı bir düzenleyicinin önizleme paneli için çizer.
>
> - init, içinde bulunduğunuz dizini belge kökü sayar. Sayfaların duracağı yerden çalıştırın (genellikle önce docs/ alt dizinine geçin).
> - Kaynak dizinleri MD (ya da eski JSON) dosyalarını ve tek bir index.html giriş taslağını tutar; böylece IDE üzerinden sunulan akışlar geliştirme sunucusu çalışmadan da işler.
> - build aynı sonucu verir; yeniden çalıştırmak güvenlidir. dist/standalone/ ve dist/site/ her seferinde silinir.
> - clean dist/ dizinini tümüyle kaldırır — zaten yoksa hiçbir şey yapmaz.
> - serve manifestoyu her istekte yeniden üretir — kaynağa hiçbir şey yazılmaz.
> - jsonschema zorunlu bir bağımlılıktır (sayfa doğrulaması); pagefind ise isteğe bağlı `oku[search]` ek paketidir (arama dizini).

## oku init {#init}

Belge kökü başına bir kez. Sayfaların _oku/chrome.js gibi yolları kullanabilmesi için bir _oku sembolik bağı ve IDE üzerinden sunulan akışların doğrudan açtığı bir index.html giriş taslağı oluşturur (IntelliJ'in yerleşik HTTP sunucusu, Live Server vb.). İkisi de içinde bulunduğunuz dizine iner — örtük bir docs/ alt dizini yoktur.

index.html ağacın giriş sayfasıdır. Yanında bir index.md varsa o sayfayı gösterir; yoksa ağacın bütün sayfalarını özetleriyle listeler. Listenin başlığı kit.json'daki name'dir (yoksa site ağacının etiketindeki sözcük), girişi kit.json'daki description'dır ve ağacın dilinde yazılır: kit.json'daki defaultLanguage, yoksa sayfaların çoğunun dili. Her sayfanın site ağacı ona geri götürür. init kabuğu bu dilde yazar; oku serve ve oku build onu güncel sayfa listesiyle verir, yani ağaç büyümeden önce yazılmış bir kabuk da bütün sayfaları listeler.

```bash
cd ~/path/to/your-project/docs
oku init

# ✓ Linked /path/to/your-project/docs/_oku -> /path/to/oku/kit
# ✓ Created /path/to/your-project/docs/index.html
#
#   Author pages as <name>.md next to index.html (JSON still works).
#   Open index.html in your IDE, or run `oku serve` from the
#   project root for a live-reloading dev server.
```

> [!NEUTRAL] Yinelenebilir ve kendini onarır
> init'i yeniden çalıştırmak güvenlidir. Sembolik bağ zaten kite çözümleniyorsa "already linked" yazar. Bayat bir hedefi gösteriyorsa (örneğin kit deposu taşınmışsa) init onu sessizce tazeler. Kurulu araç projeleri tek bir sabit yol üzerinden bağlar: `~/.local/share/oku/kit` (ya da `$XDG_DATA_HOME/oku/kit`). Araç her çalıştığında bu yolu kendi dosyalarına yeniden yöneltir; böylece aracı yeniden kurmak, başka bir Python sürümüyle bile, projenin bağını boşa düşürmez. `uv run` ya da [`bin/oku`](#f/bin/oku) ile çalışan bir çalışma kopyası kendi `kit/` dizinine doğrudan bağlanır ve sabit yola dokunmaz. _oku konumunda sembolik bağ olmayan bir dosya varsa bu kullanıcı verisi sayılır ve işlem reddedilir. Var olan bir index.html'e dokunulmaz, böylece düzenlemeleriniz korunur.

## oku build {#build}

İçinde bulunduğu dizini gezer, bütün dist çıktılarını üretir. dist/site/ dizinini yayımlamadan önce, dist/standalone/ dosyalarını paylaşmadan önce ya da arama dizininin tazelenmesi gereken her seferde çalıştırın. Kaynak dizinine hiçbir zaman yazılmaz.

```bash
cd ~/path/to/your-project
oku build

# ✓ Doctree check: 6 page(s) clean
# ✓ Wrote dist/site/site-manifest.json (6 JSON page(s))
# ✓ Wrote dist/site/llms.txt
# ✓ Synthesized 6 stub(s) for pages without on-disk .html
# ✓ Pagefind index built: dist/site/pagefind/
# ✓ Built 6 HTML file(s):
#
#   standalone (inline, send-as-file):
#                file:///.../dist/standalone/docs/index.html
#                ...
#
#   site (shared assets, multi-page):
#   site root:   file:///.../dist/site
#                ...
```

```oku-step-flow
{"steps":[{"t":"*.json ve *.md sayfalarını özyinelemeli gez","b":"dist/, _oku/, node_modules/, .git/, venv/, __pycache__/, bütün nokta ile başlayan dizinler ve kit.json içindeki skip_dirs girdileri atlanır. Proje isterse .gitignore dosyasını da bu listeye ekleyebilir: kit.json içinde \"skip_gitignored\": true — varsayılan olarak kapalıdır, çünkü bir projenin sürüm denetiminin dışında tuttuğu şey ile sitesinin dışında tuttuğu şey ayrı sorulardır. Açıkken git'in neyi elediğini check ve build tek satırda söyler. kind:\"page\" taşıyan dosyalar (ve bütün .md dosyaları) sayfa sayılır."},{"t":"Şema doğrulaması","b":"Her sayfa kit/schema/page.schema.json şemasına göre denetlenir. Hatalar alan yollarıyla birlikte yazılır. jsonschema zorunlu bir bağımlılık olduğundan kurulu bir oku bu geçişi her zaman çalıştırır; düz `python3 bin/oku` yolu bunu atlayabilir, orada build tek satırlık bir ipucu yazıp geçer."},{"t":"build_standalone — sayfa başına tek dosya (insanlar, file://)","b":"Her sayfa için HTML taslağı bellekte üretilir; chrome.css/.js, chrome-boot.js, renderer.js, sayfa JSON'u, kit paketi ve site manifestosu çekirdeği (window.__okuManifest) dosyanın içine gömülür. Sayfa başına kendi kendine yeten tek dosya; yan dosya yok. Çıktı, dizin yapısı korunarak dist/standalone/ altına yazılır."},{"t":"build_site — çok sayfalı yayımlanabilir çıktı (insanlar, HTTP)","b":"Sayfa başına bir taslak yazılır ve kaynak JSON, dizin yapısı korunarak dist/site/ altına kopyalanır. Kit bir kez dist/site/_oku/ içine kopyalanır. Site kökünde, kopyalanmış kitin yanında tek bir site-manifest.json yazılır (chrome.js belge kökünü _oku/ dizininin durduğu yerden çözer ve manifestoyu çalışma anında oradan çeker). Dizine alınması için çıkarılan metin gizli data-pagefind-body içine yerleştirilir."},{"t":"build_llms_txt (LLM tüketicileri)","b":"Site kökünde, manifestonun yanına tek bir llms.txt site haritası (llmstxt.org uzlaşımı) bırakılır. Yapay zekâ için asıl yüzey .md sayfa kaynaklarının kendisi olduğundan ikiz bir ağaç üretilmez."},{"t":"Pagefind dizini (isteğe bağlı)","b":"dist/site/ üzerinde pagefind çalıştırılır; önce pagefind[bin] Python paketiyle gelen ikili dosya (oku[search] ek paketiyle kurulur), sonra PATH üzerindeki pagefind, sonra npx pagefind denenir. Çıktı dist/site/pagefind/ altına yazılır. Hiçbiri yoksa kurulum ipucuyla birlikte sessizce geçilir."}]}
```

> [!WARN] build, denetim hatasında durur
> Doküman ağacı denetimi önce çalışır ve bir hata derlemeyi 1 çıkış koduyla bitirir: bir şema hatası, motorun yanlış çizeceği ya da hiç çizemeyeceği bir yükü adlandırır; onu yayımlamak bozuk sayfayı okurun önüne koymak demektir. Hatalar her iki durumda da yazdırılır. `--allow-errors`, henüz düzeltmeye hazır olmadığınız eski bir sayfa varsa derlemeyi yine de sürdürür ve bu yolu seçtiğini konsolda söyler.

> [!NEUTRAL] build --changes-since değişeni imler
> `oku build --changes-since <rev>`, her sayfayı aynı dosyanın `<rev>` git sürümüyle karşılaştırır ve değişen blokları kenar boşluğunda bir çizgiyle imler; okur imleri sunum menüsünden gizleyebilir. Varsayılan olarak kapalıdır. Commit olmayan bir sürüm ya da git deposu dışındaki bir ağaç derlemeyi 2 çıkış koduyla durdurur. Bir bloğun nasıl karşılaştırıldığı: [Değişiklik imleri](reference.tr.md#change-marks).

> [!NEUTRAL] build dist ağaçlarını önce boşaltmaz, yerine koyar
> Her sayfa önce `dist/.build-<pid>/` içine yazılır, en sonda yerine taşınır. Yarıda kalan bir derleme yalnızca yeni sayfalara mal olur; önceki dist/standalone/ ve dist/site/ olduğu gibi durur ve hata, yığın izi yerine bunu söyler. Eski ağaçlar da bu takas anında temizlenir: daha eski bir sürümden kalan dist/markdown/ ve sunum sırasında kullanılan Pagefind dizini dist/_search/ — bayatlamış bir dizin, kaynakta artık olmayan sayfalar için cevap vermeye devam eder. dist/ altına kendi koyduğunuz her şeye ne build ne de oku clean dokunur.

### Okuduğum sayfanın güncel olduğunu nereden bilirim? {#build-provenance}

İçeriğe bakarak anlayamazsınız; giderilmiş bir kusurun eski bir dosyadan ikinci kez bildirilmesi böyle olur. Bu yüzden üretilen her sayfa, kendi künyesini kenar çubuğunun altında, site ağacının hemen altında taşır:

```
oku v0.6.5 · kit 2026-08-14-r37
built 3 days ago                     [Rebuild]
```

`kit`, `oku --version` çıktısındaki alanın aynısıdır ve aynı biçimde yazılır; böylece kenar çubuğu ile uçbirim doğrudan karşılaştırılabilir. Damga kendi tarihini taşır — güncel numarayı bilmeden "bu dosya ne kadar eski" sorusunu tek bir sayının yanıtlamasını sağlayan şey budur.

**Rebuild bir komut kopyalar. Komutu çalıştırmaz, çalıştıramaz da.** `file://` adresinden ya da durağan bir sunucudan açılan bir sayfanın kabuğa ulaşan bir kanalı yoktur. Canlı sunucusu olan tek yüzey `oku serve`'dür; orada da `_oku/` kurulu kiti gösterir, yani sunulan sayfa hiçbir zaman bayat olan değildir — gerçek bir yeniden üretme düğmesi yalnızca kimsenin ihtiyaç duymadığı yerde çalışırdı. Tıklama komutu hem gösterir hem kopyalar:

```bash
cd ~/code/notes && oku build
```

`cd` şundan var: üretilmiş bir dosya kaynağının nerede durduğu hakkında hiçbir şey söylemez, siz de onu başka bir yerden okuyorsunuz. Yol, ev dizininizin altındaysa `~` ile kısalır ve yalnızca `dist/` içine ve tek dosyalık sayfalara yazılır — sürüm denetimine giren `index.html` taslağına hiçbir zaman yazılmaz.

**Makineden çıkacak bir sayfa komuttan vazgeçebilir.** `~/code/notes` bir hesabı değil bir dizin düzenini adlandırır; ama düzen de sayfanın ulaştığı herkese verdiği bir bilgidir. kit.json içinde `"rebuild_command": false` yazarsanız komut da düğme de gider — kapalı bir düğme durumu yoktur, çünkü alan yokken kenar çubuğu hiçbir şey çizmez:

```json
{"name": "notes", "rebuild_command": false}
```

Üretildiği yeri değil üretilen dosyayı anlatan her şey kalır: sürüm, kit damgası, derleme yaşı ve sapma uyarısı. Varsayılan olarak açıktır, çünkü bu bölümün var olma nedeni ne kadar eski olduğunu söyleyemeyen bir sayfaydı — nereden geldiğini söylememesi gereken sayfa istisnadır, istisna da projenin isteyeceği bir şeydir.

Sayfanın size söyleyemeyeceği şey, kurulu kitin ne kadar gerisinde kaldığıdır. Bunu öğrenmek ağa sormak demektir; bir belge de bir meslektaşınız açtı diye kendi başına ağa çıkmamalıdır. Bu karşılaştırmayı, iki sayıyı da elinde tuttuğu tek anda, `oku build` yazdırır:

```
✓ Built 12 HTML file(s):
  kit 2026-08-11-r33 → 2026-08-14-r37
```

### Bir sayfa şekillerini okur onlara geldikçe çizebilir mi? {#lazy-figures}

Bütün ağaç için kit.json'a `"lazy_figures": true`, tek bir sayfa için ön bilgisine `lazy_figures: true` yazın. Sayfanın değeri ağacınkini geçersiz kılar; ağacın açtığı ayarı bir sayfa `false` ile kapatabilir. Derleme bu seçimi iki ağaçta da `<html>` öğesine işler. İkisi de yazılmamışsa her şekil sayfa yüklenirken çizilir.

Ayar açıkken bir grafik ya da diyagram ekrana bir buçuk ekran yaklaştığında çizilir, kalanlar tarayıcı boşta kaldıkça birer birer gelir; böylece çok şekilli bir sayfa daha erken görünür. Okurun ilk göreceği şekiller ilk boyamadan önce çizilir. Bir bölüme bağlantıyla gelen okur, üstündeki şekiller çizilirken o bölümden kaymaz. Yazdırma ve `oku verify` bekleyen bütün şekilleri önce çizer.

```json
{"name": "notlar", "lazy_figures": true}
```

### `oku --version` neyi yanıtlar {#version-line}

Aynı sorunun öbür ucu: "bu sayfa ne kadar eski" değil, "onu üreten araçta okuduğum düzeltme var mı".

```
oku 0.6.5 · kit 2026-08-23-r67 · src sha256:014095589d4b · as of 2026-08-23 09:15 · assets /Users/siz/.local/share/uv/tools/oku/...
```

| Alan | Neyi okur | Neyi yanıtlar |
|---|---|---|
| `oku` | paket sürümü | hangi sürüm |
| `kit` | chrome.js içindeki elle artırılan damga | *kit* değişti mi |
| `src` | tekerleğin gönderdiği her dosya üzerinden sha256 | bu yapı bir başkasıyla bayt bayt aynı mı |
| `as of` | aynı dosyalar arasındaki en yeni değişiklik zamanı | bu yapı verilen bir tarihten eski mi yeni mi |
| `assets` | kurulu kitin yeri | kitin hangi kopyası okunuyor |

`src` karşılaştırır, sıralamaz. İki yapı ya eşleşir ya eşleşmez; bir özet hangisinin önce geldiğini söyleyemez — üstelik on iki çıplak onaltılık karakter olarak basıldığında kısaltılmış bir git commit'ine de benzer, nitekim bir okuyucu bunun üzerinde `git cat-file` çalıştırıp "Not a valid object name" yanıtını aldı. `sha256:` öneki bu yüzden değerin bir parçası; sıralayan alan ise `as of`: ayın 22'sinde 16:38'de inen bir düzeltme, aynı günün 11:53'ünde tarihlenen bir yapıda yoktur.

`uv tool install` her dosyayı kurulum anında yazar; bu yüzden `as of`, kurulu bir araç için kurulum zamanı, bir çalışma kopyası için son düzenleme zamanıdır. İkisi de "şu ana kadarki kod" demektir, alanın adı da bundan gelir.

## oku clean {#clean}

Derlemenin dist/ altına yazdığı ağaçları — standalone/, site/, _search/ ve eski bir derlemeden kalan markdown/ — kaldırır, başka hiçbir şeyi değil. Yinelenebilir; dist/ dizini ise ancak içinde bunlardan başka bir şey yoksa silinir. Kaynak dosyalara ve _oku sembolik bağına dokunulmaz.

```bash
oku clean

# ✓ Removed /path/to/your-project/dist

# İçeride size ait bir şey varsa:
oku clean

# ✓ Removed dist/standalone, dist/site
#   Kept 2 entries oku did not write: NOTES.md, keepme

# Second run, nothing left:
oku clean

# ✓ Nothing to clean — /path/to/your-project/dist does not exist.
```

- Bir sürüm çıktısı yayımlamadan, dal değiştirmeden önce ya da sadece temiz bir derlemeden emin olmak için işe yarar.
- Zincirlemek güvenli: oku clean && oku build.
- Kaynak sayfalara, _oku sembolik bağına ya da kit.json'a dokunmaz. Yalnızca üretilmiş çıktıyı siler.
- dist/ yaygın bir addır, bu aracın sahip olduğu bir dizin değil. Eskiden dizinin tamamı kaldırılıyordu; yanına bırakılmış bir dağıtım betiği ya da veri dosyası da onunla birlikte gidiyordu. Artık kalanlar çıktıda adlarıyla listeleniyor.

## oku pack {#pack}

Adını verdiğiniz sayfaları tek bir dizine yazar; ağaçlarından başka hiçbir şeyi almaz. Bütün bir derlemeden tek bir sayfa paylaşıldığında ağacın geri kalanı da onunla gidiyordu. `site-manifest.json`, llms.txt ve arama dizini yanındaki her sayfanın adını taşıyordu. Sayfanın taşıdığı bir not dosyası da yazıldığı makinedeki mutlak yolları içinde tutuyordu. Bir pakette yalnızca şunlar bulunur: adı verilen sayfalar, bu sayfaların düz yazıdaki `.md` bağlantılarıyla ulaşılan, aynı projedeki bütün sayfalar ve bunlardan herhangi birinin gösterdiği her yerel dosya. Görseller, PDF'ler dahil `#f/` dosyaları, `.md` notları ve betikler gerçek birer dosya olarak gelir.

```bash
oku pack raporlar/evrad.md --out ~/share/evrad

# ✓ Packed 1 page(s), 85 file(s) into /Users/you/share/evrad
#   entry: raporlar/evrad.html
```

Dizin, içinde yalnızca bu sayfaların olduğu bir dist/site ağacıdır. Bütün adresleri görelidir, bu yüzden hangi yol önekinin altında sunulursa sunulsun çalışır. Kit de içindedir; mermaid, Prism ve yazı tipleri dahil. Hiçbir şey bir CDN'den yüklenmez. index.html, betik kullanmadan, adı ilk verilen sayfaya yönlendirir. Arama dizini ve yeniden derleme komutu pakete girmez. Bir PDF çipine tıklayınca PDF, tarayıcının kendi görüntüleyicisinde yeni bir sekmede açılır.

`_pack.json`, paketi barındıracak taraf için paketi tanımlar. Giriş sayfasını, ön bilgiden gelen başlığını ve özetini, her sayfayı düz metniyle (başlıklar, paragraflar, liste maddeleri, tablo hücreleri) ve her dosyayı boyutu, SHA-256 özeti ve türüyle listeler.

`--out` dizinine bir şey yazılmadan önce derlenen paket denetlenir. Aşağıdakilerden biri bulunursa paketleme 1 koduyla durur ve `--out` olduğu gibi kalır:

| Bulgu | Anlamı |
|---|---|
| `home-path` | Paketteki herhangi bir dosyada bir ev dizinine giden yol (`/Users/<ad>/`, `/home/<ad>/`). PDF'in üst verisi, `.docx` ve `.xlsx` dosyalarının parçaları ve sayfanın içindeki görseller de okunur; PDF'in sayfalarına çizilen metin okunmaz. Düzelteceğiniz dosyada gösterilir: yolu pakete taşıyan not dosyası ve satırı. |
| `outside-package` | Paketteki bir dosyaya varmayan yerel bir başvuru. Proje dışında kalan bir dosya ya da sayfa, kökten başlayan bir yol ya da var olmayan bir sayfaya bağlantı olabilir. Başka bir projenin sayfası ancak komut satırında adı verilirse pakete girer. |
| `external-load` | Başka bir kaynaktan yüklenen betik, stil dosyası, görsel, yazı tipi, çerçeve ya da istek. Başka sitelere düz bağlantılara izin verilir; bunlar not olarak listelenir. HTML yorumları da not olarak listelenir: okur onu sayfada görmez, ama paketi alan herkes ona sahip olur. |
| `check` | Paketlenen bir sayfa için `oku check` komutunun bildirdiği bir hata. |
| `kit-incomplete` | Kitin yerel kopyası eksik; sayfalar bir CDN'e başvururdu. |

Denetimi atlatan bir seçenek yoktur. Kaynağı düzeltip yeniden paketleyin. 2 çıkış kodu kullanım hatasıdır: eksik ya da `.md` olmayan bir sayfa, veya içinde önceki bir paketten başka bir şey bulunan bir `--out` dizini.

### Birçok paket için tek kit {#pack-kit-url}

Çok sayıda paket sunan bir sunucunun her pakette kitin ayrı bir kopyasını tutması gerekmez. `--kit`, [`oku kit export`](#kit-export) ile yazılmış kiti; `--kit-url`, sunucunun onu sunduğu adresi verir:

```bash
oku kit export --out ~/share/k
oku pack raporlar/evrad.md --out ~/share/evrad --kit ~/share/k --kit-url /k/

# ✓ Packed 1 page(s), 12 file(s) into /Users/you/share/evrad
#   entry: raporlar/evrad.html
#   kit:   /k/ + core-837c63c05697ffd1, fonts-1ca9514ee0aabc85, katex-c851dfdfff55f45a, mermaid-c7edbe33be3ba58a, prism-5dbf9d52ebfeaf7b (not carried; serve the export there)
```

Bu durumda pakette `_oku/` dizini olmaz. Sayfanın kite yaptığı her başvuru, aradığını tutan katmana gider. Her sayfadaki betikler ve stil dosyası çekirdek katmana bakar; `?v=` damgası taşımazlar, çünkü katmanın adı içeriğiyle birlikte zaten değişir. Yazı tipleri, stil dosyası üzerinden yazı tipi katmanından gelir. Sayfanın sonradan yüklediklerinden mermaid, KaTeX, Prism ve sözdizimi tanımları kendi katmanlarından; İngilizce olmayan bir sayfanın çeviri tablosu ile `kit.json` dosyasında adı geçen sözlük ve bağlantı kayıtları çekirdekten gelir. Her sayfa paketin kökünü de kendi konumuna göre yazar. Böylece paket hangi yol öneki altında sunulursa sunulsun çalışır. `_pack.json` dosyasına `"kit": {"url": "/k/", "layers": [...]}` eklenir. Sunucu, sayfaların o adreste hangi katmanları beklediğini buradan öğrenir.

`--kit` ile `--kit-url` birlikte verilir. Adres kökten başlayan ve `/` ile biten bir yol olmalıdır. Başka her biçim 2 koduyla reddedilir: göreli bir yol, bir şema ya da sunucu adı, bir sorgu, boş ya da nokta olan bir bölüm. Başka bir oku sürümünün yazdığı kit de 2 koduyla reddedilir, çünkü bu sürümün sayfalarını o sürümün çizicisi çalıştırırdı. Denetim bu seçenekler yokken nasıl çalışıyorsa öyle çalışır. Tek fark, kit adresinin altındaki bir başvurunun paketle değil, dışa aktarılan kitin dosyalarıyla karşılaştırılmasıdır. Seçenekler verilmezse hiçbir şey değişmez.

### Taşınan dosyalar ayrı dosya olarak {#pack-sidecar-files}

Bir sayfa, rozetlerinin adını verdiği her dosyanın metnini varsayılan olarak kendi JSON dosyasının içinde taşır. Böylece paket, sunucunun zaten sunduğu dosyalarla sınırlı kalır. Ama büyük dosyalara değinen bir sayfa geç açılır, çünkü okur ilk başlıktan önce taşınan her dosyayı indirir. `--sidecar-files`, 1 KB ve üstündeki her metni ve resmi `_oku-files/<özet>.<uzantı>` altına bir kez yazar ve sayfanın JSON dosyası onu adıyla gösterir. Okurun tarayıcısı bir dosyayı ancak okur rozetini açınca ya da üzerine gelince ister. `oku build`, `dist/site` için aynısını yapar. Tek dosyalık sayfa her dosyayı içinde tutar, çünkü diskten açılan bir sayfa bir şey isteyemez.

```bash
oku pack raporlar/evrad.md --out ~/share/evrad --sidecar-files
```

Bu durumda sunucu `_oku-files/` altındaki her dosyayı, paket köküne göre yolundan, GET ile sunmalıdır. Metin dosyaları `.txt` ile biter, resimler kendi uzantısını korur. Dosyanın adı içeriğinin SHA-256 özetinin başıdır, bu yüzden sunucu onu süresiz önbellekte tutabilir. `_pack.json` bu dosyaları da her dosya gibi listeler. Bir dosya gelmezse rozetin kartı ve görüntüleyici bunu söyler ve HTTP durumunu verir. Denetim bu dosyaları da okur, yani birinde geçen bir ev dizini yolu paketlemeyi yine durdurur.

## oku kit export {#kit-export}

Bir sayfanın çalışırken yüklediği kiti yazar. Sunucu onu, [`--kit`](#pack-kit-url) ile hazırlanan bütün paketler için bir kez sunar.

```bash
oku kit export --out ~/share/k

# ✓ Exported kit 2026-12-27-r136: 5 layers, 349 file(s), 8.6 MB into /Users/you/share/k
#   core-837c63c05697ffd1  16 file(s), 0.9 MB
#   fonts-1ca9514ee0aabc85  14 file(s), 0.8 MB
#   katex-c851dfdfff55f45a  22 file(s), 0.6 MB
#   mermaid-c7edbe33be3ba58a  1 file(s), 5.8 MB
#   prism-5dbf9d52ebfeaf7b  296 file(s), 0.6 MB
```

Her katman, içeriğinden adlandırılmış bir dizindir: 16 onaltılık basamak, katmanın içindeki yollarla yazılmış ve sıralanmış `yol<TAB>sha256` satırlarının SHA-256 özetinin başıdır. Çekirdekte chrome.css, chrome.js, chrome-boot.js ve renderer.js her derlemenin gönderdiği gibi küçültülmüş hâlde durur; `i18n/`, `glossary/` ve `extrefs/` tabloları da oradadır. Öteki dört katman yerel kopyaları tutar, her dosya `vendor/` altındaki yoluyla. `schema/` dışarıda kalır, çünkü hiçbir sayfa bir şema ya da `examples.json` yüklemez. Bu dosyalar `oku check` ve `oku spec` için vardır.

Katmanlar yeni bir oku sürümünün okura maliyetini küçük tutar. Yalnızca oku'nun kendi kodunu değiştiren bir sürüm yalnızca çekirdeğin adını değiştirir; mermaid, KaTeX, yazı tipleri ve sözdizimi tanımları adlarını korur. Her adresi kalıcı olarak tutan bir sunucu okura yalnızca yeni çekirdeği gönderir ve yalnızca onu saklar. Yeni yazı tipleri çekirdeği de değiştirir, çünkü stil dosyası yazı tipi katmanının adını verir.

Kurulu aynı oku her çalıştırmada aynı baytları yazar ve bunların içinde zaman damgası yoktur. Bu yüzden prism katmanı, bu makinedeki derlemelerin o güne kadar indirdiği tanımları değil, sabitlenmiş Prism sürümünün bütün sözdizimi tanımlarını taşır (293 dosya, `~/.cache/oku/` altına bir kez indirilir). O küme büyür ve her yeni tanım katmanın adını değiştirirdi.

`--out` yalnızca bu oku'nun katmanlarını tutar; oradaki önceki bir dışa aktarımın yerini alır. Dizini kendisi sunan bir sunucu, her yeni dışa aktarımı eskilerin yanına kopyalayarak önceki katmanları korur; iki katman hiçbir zaman aynı adı taşımaz.

Yerel kopya eksikse ya da bir sözdizimi tanımı indirilemezse 1 koduyla çıkar ve hiçbir şey yazmaz. `--out` dizininde bir kit dışa aktarımının yazmayacağı bir dosya varsa 2 koduyla çıkar.

## oku spec {#spec}

Herhangi bir blok türü ya da grafik türü için doğrudan yapıştırılabilir
bir veri gövdesi yazdırır. Kitte 15 blok türü, 53 grafik türü ve 3 satır
içi tür var; bunların biçimi, yazarın o an yazdığı sayfaya bakarak
çıkaramayacağı tek şey.

```bash
oku spec                # bütün adlar, gruplanmış
oku spec sankey         # yapıştırmaya hazır çit
oku spec table --json   # çitsiz, yalnızca veri gövdesi
oku spec filepath       # satır içi bir tür: yazımı ve ne zaman kullanılacağı
oku spec front-matter   # sayfa düzeyindeki her anahtar ve ne işe yaradığı
oku spec kit            # kit.json'daki her anahtar ve ne işe yaradığı
```

Üç satır içi tür — [filepath](reference.tr.md#filepath),
[glossary-term](reference.tr.md#glossary-term) ve
[ext-ref](reference.tr.md#ext-ref) — çit olarak değil, cümlenin içinde
bir bağlantı olarak yazılır; burada listelenene kadar hiçbir yerde
listelenmiyorlardı. Her biri hem yazımını hem de *ne zaman* ona
uzanılacağını anlatan bir notu yazdırır: yazım "nasıl" sorusunu
karşılar, kod aralığı ile rozet arasında karar veren yazar ise "ne
zaman" diye sorar.

Bu listedeki iki ad blok türü değil. `front-matter` sayfa düzeyindeki bütün
anahtarları, `kit` ise ağacın `kit.json` dosyasındaki bütün anahtarları
yazdırır. İkisi de yanına yazılmış bir listeyi değil, belgelediği şemayı
okur; bu yüzden araçtan geri kalamazlar — nitekim `kit.json`, kitin okuduğu
ama kendi şemasının kabul etmediği beş anahtarı bu yüzden taşıyabildi.

```oku-table
{"headers":["Argüman","Varsayılan","Etkisi"],"rows":[["`name`","—","Bir blok türü (`table`, `kpi-grid`, …), bir grafik türü (`sankey`, `gantt`, …) ya da iki başlıktan biri: `front-matter` ve `kit`. Bütün adları listelemek için boş bırakın. Tanınmayan bir ad 1 ile çıkar ve en yakın eşleşmeleri önerir."],["`--json`","kapalı","Çiti değil, yalnızca veri gövdesini yazdırır. Veri gövdesini program içinde oluştururken işe yarar."]]}
```

Örnekler tekerleğin içinde dağıtıldığı için bu komut, aracı kuran her
projede çalışır — kitin kendi belge ağacında duran
[kaynak sayfasının](reference.tr.md) aksine. Her örneğin hem şemaya hem
de yapısal denetimlere uygunluğu sınanır; dolayısıyla yazdırdığı şey
`oku check`'ten olduğu gibi geçer.

## oku done {#done}

Bir sayfanın teslim kapısı, tek çağrıda: denetim, derleme ve tarayıcı,
bu sırayla; ilk başarısız aşamada durur. Yazar bir sayfayı yazdıktan
sonra bunu çalıştırır; skill yönergesinin istediği tek komut da budur.

```bash
oku done raporlar/aracı-karşılaştırma.md

# ✓ check: aracı-karşılaştırma.md clean (strict)
# ✓ build: dist/standalone and dist/site written
# ✓ verify: renders clean at 1440px and 360px
# → deliver /…/raporlar/dist/standalone/aracı-karşılaştırma.html
```

```oku-table
{"headers":["Aşama","Ne yapar"],"rows":[["Denetim","Sayfanın ağacı üzerinde `oku check --strict` — sayfanın üstündeki en yakın `kit.json`, yoksa kendi klasörü — ve bu sayfanın bulgularını bildirir. Uyarılar da kapıyı düşürür. `--fix` ile yapılan yeniden yazım önce uygulanır. Türlü bir blok içindeki bulgunun ardından, o blok ya da grafik türü için `oku spec` çıktısındaki yük gelir; düzeltme arama değil, kopyalamadır."],["Derleme","O ağaçta `oku build`, başarısız olmadıkça sessiz. Ağaçtaki başka bir sayfadaki hata derlemeyi durdurur ve kapı bunu söyler."],["Doğrulama","`oku verify` denetimleri, bu sayfanın tek başına dosyası üzerinde, 1440px ve 360px genişlikte."]]}
```

Son satır teslim edilecek dosyadır. Çıkış 0 temiz teslim, 1 düzeltilecek
bir bulgu, 2 ise denetlenip derlendi ama doğrulanacak tarayıcı yok
demektir (`oku[verify]` eki; `./ctl deploy` onu kurar). `--no-browser`
derlemeden sonra durur ve sayfanın doğrulanmadığını söyler.

## oku verify {#verify}

Üretilen sayfaları başsız bir tarayıcıda açar ve kaynak denetiminin
göremediğini bildirir. `oku check` kaynağı okur; bu, sonucu okur.

```bash
oku build && oku verify

# ✓ 38 page(s) render clean: 19 standalone at 1440px and 360px, 19 in dist/site at 1440px
```

```oku-table
{"headers":["Denetlenen","Kaynak denetimi neden göremez"],"rows":[["Diyagramlar çizildi mi","Kaynak ayrıştırılıyor; asıl başarısız olan çizici ve bu yalnızca tarayıcıda görülür."],["Hiçbir figür boş kutu değil","Geçerli ama yanlış bir veri gövdesi doğrulamayı geçer ve hiçbir şey çizmez. Şemanın yapısı gereği ulaşamadığı hata budur."],["1440px ve 360px'te yana kaydırma yok","Taşma bir geometri sorunudur; kaynakta hiçbir karşılığı yoktur."],["Konsol ya da sayfa hatası yok","Bir adacığın betiği hata fırlattığında bunu hiçbir durağan denetim göremez."]]}
```

Tarayıcı gerekir: playwright `oku[verify]` ekiyle gelir; oku deposunda
`./ctl deploy` aracı bu ekle kurar ve playwright'ın beklediği chromium'u
indirir. Tarayıcı yoksa komut bunu söyler ve 2 ile çıkar; almadığı bir
başarıyı bildirmez.

Uzak bir adrese giden isteğin başarısız olması yok sayılır — bu, sayfanın
değil ağın durumudur ve yazarın düzeltemeyeceği sebeplerle başarısız olan
bir denetime kimse güvenmez. Yerel dosyaların eksikliği bildirilir.

`oku verify --webkit` her bağımsız sayfayı ayrıca WebKit'te açar —
iPhone'daki bütün tarayıcıların altındaki motor — 390x664 dokunmatik
bir görüntü alanında, telefonun piksel yoğunluğuyla. Yalnızca Safari'nin
bozduğu bir yerleşimi aksi hâlde okur bulur. İsteğe bağlıdır, çünkü
WebKit ikinci bir tarayıcı indirmesidir: oku'yu çalıştıran python ile
`python -m playwright install webkit` onu indirir; eksikse komut o
python'u adıyla söyler. Bayraksız çalıştırma değişmez.

## oku pdf {#pdf}

Bir sayfayı PDF'e basar; `oku verify`'ın kullandığı başsız Chromium'la.
Sayfa, `oku build`'in bağımsız dosyayı yazdığı yoldan üretilir; yani PDF,
okura teslim edilen sayfanın kâğıttaki hâlidir.

```bash
oku pdf docs/report.md                  # → dist/pdf/docs/report.pdf
oku pdf docs/report.md -o report.pdf --format letter
oku pdf dist/standalone/report.html     # derlemenin zaten yazdığı bir sayfa
```

Önce sayfaya, kendi ağacı içinde, derlemedeki gibi `oku check` çalışır.
Bir hata komutu durdurur ve PDF yazılmaz. Kiti hâlâ bağlantıyla yükleyen
bir `.html`, `oku init`'in yazdığı kabuktur; bu durumda yanındaki `.md`
basılır. `dist/standalone/` altındaki bir sayfa olduğu gibi, denetimsiz
basılır, çünkü denetlenecek bir kaynağı yoktur. `dist/site/` altındaki bir
sayfa geri çevrilir: içeriğini bir sunucudan ister; komut, yerine hangi iki
dosyanın verilebileceğini söyler.

`-o` verilmezse PDF, sayfanın kendi yoluyla `dist/pdf/` altına yazılır;
aynı adlı iki sayfa tek dosyaya yazmaz. `-o` bir `.pdf` dosyası ya da bir
klasör alır. Dosya ya bütün yazılır ya hiç; `oku build` ve `oku clean`
`dist/pdf/` klasörüne dokunmaz. Çizilen sayfadaki sorunlar, örneğin
çizilemeyen bir diyagram, sonuçla birlikte yazdırılır.

```oku-table
{"headers":["PDF ne yapar","Neden"],"rows":[["Kit her şeyi çizene kadar bekler","Grafikler, diyagramlar ve formüller farklı anlarda biter; sabit bir bekleme hangisi o an bitmişse onu basar. Komut sayfanın kendi işaretlerini bekler: çizicinin yürüyüşü, her figürün çizilmesi (okur için bekletilen figürler, baskıda olduğu gibi şimdi çizilir), süren iş kalmaması, her diyagramın çizilmesi ve fontların yüklenmesi. Oraya hiç varamayan bir sayfa hatadır; delikli bir PDF değil."],["Ağı reddeder","Yerel dosya olmayan her istek reddedilir ve çıktıda adıyla söylenir. Kit, mermaid, Prism, KaTeX ve yazı yüzleri üretilen sayfanın yanındaki yerel kopyadan gelir; PDF'e gömülen fontlar o kopyadakilerdir."],["Açık temayla, A4'e basar","Temiz bir tarayıcı: saklı tema, yazı boyu, genişlik ya da sabitlenmiş çekmece yok. Koyu tema kâğıda geçmez; okurun süzdüğü bir tablo bütün satırlarıyla basılır."],["Sayfaları numaralar","Her yaprağın alt kenar boşluğunda sayfa numarası ve toplam."],["Blokları bölmez","Başlık, ardından gelen blokla kalır. Figür, kod bloğu ya da uyarı kutusu bölünmez. Uzun bir tablo satır aralarından bölünür ve sütun başlıkları her yaprağın tepesinde yinelenir."],["Ekranı geride bırakır","Kenar çubuğu, ray, köşe düğmeleri ve araç çubukları basılmaz. Bir web bağlantısı adresini sözcüklerinin ardına yazar ve tıklanabilir kalır. Başka bir sayfaya ya da dosyaya giden bağlantının yalnızca sözcükleri kalır, çünkü PDF onlar olmadan yola çıkar. Başlıklar PDF'in yer imleri olur."]]}
```

Sayfa kuralları `chrome.css`'tedir (`@page` ve `@media print`); tarayıcıdan
basan bir okur da aynı yaprağı, numaraları ve bölmeleri alır. `oku verify`
ile aynı tarayıcıyı ister: `oku[verify]` eki ya da onun Chromium'u yoksa
komut bunu söyler ve 2 ile çıkar.

## oku vendor {#vendor}

Ortak çalışma zamanı dosyalarını bir kez indirir; böylece üretilen
sayfalar ağ olmadan da çalışır. Diyagramları mermaid çizer, kodu Prism
renklendirir, dört değişken woff2 dosyası da sayfanın ölçüsünü kuran iki
yazı tipini taşır; hepsi eskiden her sayfa açılışında dışarıdan
geliyordu.

```bash
oku vendor            # eksik olanı indir
oku vendor --update   # yeniden indir (yeni bir sürüm çıktıysa)
```

```oku-table
{"headers":["Argüman","Varsayılan","Etkisi"],"rows":[["`--update`","kapalı","Kopya yerinde olsa bile yeniden indirir. Yeni bir sürüme geçerken kullanın."],["(yok)","—","Yalnızca eksik olanı indirir. `oku build` bunu ilk seferde kendisi yapar, dolayısıyla çoğu proje bu komutu hiç çalıştırmaz."]]}
```

Dosyalar kurulu kitin `vendor/` dizinine iner; yani makine başına bir kez
indirilir ve bütün projeler aynı kopyayı kullanır. `oku build` çıktının
yanına tek bir `_oku/vendor/` kopyalar; her sayfa o kopyayı okur, orada
bulamazsa CDN'e döner.

Prism dil bilgileri bu kümenin sabit olmayan tek parçası. Kit bir temel
küme taşır; onun ötesinde her ağaç kendi yazdığını alır: `oku build`,
sayfalardaki kod çitlerini okur ve adı geçen dil bilgilerini —
bağımlılıklarıyla birlikte — derlemeden önce indirir. Böylece `hcl`
bloğu olan bir sayfa, hiç kimse hcl adını bir yere yazmadan renklenir.
Bir belge ağacının içinde çalıştırıldığında `oku vendor` da aynısını
yapar. Geri düşme burada tek yönlü: Prism yerel kopyadan yüklendiği anda
otomatik yükleyici o dizini gösterir ve tek bir dil bilgisi için CDN'e
uzanamaz. Kit bu yüzden yalnızca dizinin taşıdığını bildirdiği adları
ister, `oku check` de hâlâ eksik olan bir dil bilgisi için
`code-lang-missing` der. Hiçbir Prism dil bilgisine karşılık gelmeyen bir
ad — `text`, `console` — hiçbir bedel getirmez ve bildirilmez.

Yazı tiplerinin arkasında bilerek CDN yok. Yazı tipini dışarıdan çeken
bir sayfa, kendisini kimin okuduğunu üçüncü bir tarafa söyler; zaten
bunun için pakete alındılar. Kopya yoksa sayfa sistem yazı tipiyle
görünür ve derleme, taşımadığı bir dosyayı gösteren `@font-face` kuralı
yazmak yerine kuralı hiç yazmaz. İki Latin alt kümesi de indirilir: `ş`
ve `ğ` latin-ext içinde durur, yalnızca latin taşımak Türkçe bir kelimenin
ortasında yazı tipini değiştirir.

Bağımlılıklar sayfaların içine **gömülmez**. mermaid tek başına 5,8 MB;
buna karşılık tek dosyalık bir sayfa 1,5 MB. Gömülseydi, çizim içeren her
sayfa kendi kopyasını taşırdı. Çevrimdışı çalışmak tek dosya olmayı
gerektirmez; baytların ağ olmadan erişilebilir olmasını gerektirir.

## oku migrate {#migrate}

Sayfa-JSON kaynaklarını (v1 ya da v2) v3 markdown'a çevirir. Her `foo.json` yanındaki `foo.md` dosyasına dönüşür ve JSON kaldırılır. Göç isteğe bağlıdır — işleyici v1/v2 sayfaları süresiz kabul eder — bu yüzden diskteki kaynağı güncel yazım biçiminde istediğinizde çalıştırın.

```bash
cd ~/path/to/your-project/docs
oku migrate

#   migrated architecture.json → architecture.md
#
# Migrated 1 page(s).

# Nothing left to convert:
oku migrate

# ✓ No page-JSON files found under /path/to/your-project/docs
```

```oku-table
{"headers":["Değişken","Öntanımlı","Etkisi"],"rows":[["`path`","`.`","Göç ettirilecek dosya ya da dizin. Dizin özyinelemeli gezilir; kit.json, site-manifest.json, package.json ve tsconfig.json atlanır, sayfa olmayan her şey de öyle."],["`--dry-run`","kapalı","Değişecek dosyaları yazdırır, hiçbir şey yazmaz. Yine 0 ile çıkar."],["`--keep-json`","kapalı","Kaynak .json dosyasını üretilen .md yanında bırakır. Araçlar .json'u yeğlediğinden, kalan dosya siz onu silene kadar .md dosyasını gölgeler."]]}
```

Silmeyi güvenli kılan iki koruma var. `.md` dosyası zaten bulunan bir sayfanın üzerine yazılmaz, atlanır; ayrıca her dönüşüm, JSON silinmeden önce bellekte gidiş dönüş sınanır — üretilen markdown geri ayrıştırılıp kaynakla parmak izi karşılaştırması yapılır. Kayıpsız gidip dönemeyen sayfa atlanır, kaynağı korunur ve durumu bildirmenizi isteyen bir ileti yazılır.

Çıkış kodu yalnızca girdi yolu yoksa 1 olur; hiçbir şey göç ettirmeyen bir çalıştırma da 0 ile çıkar.

## oku check {#check}

Projedeki her sayfayı denetler — `.md` kaynaklarını da sayfa-JSON dosyalarını da. Şema doğrulaması artı yapısal ve içeriksel denetimler. Hızlıdır, milisaniyelerle ölçülür. oku becerisinin kendiliğinden doğrulama adımı olarak tasarlandı.

```bash
oku check

# ✓ 11 page(s) clean (schema + structural + content)
#
# oku check --strict       # exit 1 on warnings too
# oku check --json         # machine-parseable output
# oku check --verbose      # also surface info-level nudges
# oku check --errors-only  # suppress warnings in the report
# oku check --fix          # rewrite what can be fixed mechanically, then re-check
```

Bulgular üç önem derecesine ayrılır; `--json` çıktısında bunlar `error` / `warning` / `info` olarak görünür. Herhangi bir hata varsa (ya da `--strict` altında herhangi bir uyarı varsa) çıkış kodu 1, aksi hâlde 0 olur. Bilgi notları birer öneridir, bu yüzden rapor onları yalnızca `--verbose` ile yazdırır — ama kaç tane olduğunu ve hangi kodları taşıdıklarını her zaman söyler; çünkü hiç anılmayan bir notu kimse isteyeceğini bilemez. `--fix`, uygulayabileceği bulguları uygular — bugün bu yalnızca `path-in-code-span`; metinde, GFM hücrelerinde ve `oku-*` yüklerinin içinde yeniden yazar — sonra ağacı yeniden yazılmış hâliyle denetler, böylece okuduğunuz rapor dosyalarınızın şu anki durumudur.

```oku-table
{"headers":["Önem","Kodlar","Neyi yakalar"],"rows":[["**hata**","`schema`, `deprecated-kind`, `unknown-kind`, `invalid-block`, `duplicate-anchor`, `chart-*`, `stray-demo`, `no-title`, `front-matter-malformed`, `shadowed-source`, `data-missing`, `data-outside`, `data-unreadable`, `data-over-cap`, `data-twice`","Sayfa yapısı sorunları, kaldırıldığı hâlde hâlâ kullanılan yapı taşları, ne markdown metni ne de türü belirtilmiş nesne olan bir gövde girdisi, yinelenen bölüm / başlık kimlikleri, bozuk grafik yükleri, docs/reference.md dışında kalan örnek sayfalar, başlıksız bir sayfa, düzenlediğiniz kaynağı gölgeleyen bir .json. Ön bilgisi `---` ile açılıp `key: value` biçiminde olmayan bir satıra çarpan sayfa — blok, gövde metni olarak okunuyordur. `src` dosyası eksik, proje dışında, okunamıyor, 2 MB sınırının üstünde ya da satırları ayrıca satır içinde yazılmış bir tablo veya grafik: figür boş ya da iki kaynaktan çizilirdi."],["**hata** · markdown","`fence-not-lifted`, `setext-heading`, `island-unclosed`, `fence-unclosed`","Gövdesi bilinen bir türden tek bir JSON nesnesi olmayan `oku-*` çiti; türlü bloğa dönüşemediği için kod bloğu olarak kalmıştır. Setext (`===` alt çizgili) başlık — katı GFM alt kümesi yalnızca ATX `#` başlıklarını kabul eder. Etiketi hiç kapanmayan bir HTML adacığı: ardından gelen her şey onun içine yazılır, yani bölümün geri kalanını da içine alır — hem sayfa sonunda hem de her `##` başlığında bildirilir, çünkü bölüm sınırı, motorun tek geçişte işlediği blok dizisini bitirir. Kapanış dizisiyle hiç buluşmayan kod çiti: CommonMark'a göre geçerlidir, blok belgenin sonuna kadar uzar, ama neredeyse her zaman metnin içinde satır başına düşmüş bir ``` dizisidir — ardından gelen bütün başlıklar, paragraflar ve şekiller bir kod bloğunun içinde kalır, taşıdıkları kimlikler de sayfadan silinir. Satırın ORTASINDAKİ bir dizi hiçbir şey açmaz ve değerlendirilmez."],["**uyarı**","`process-breadcrumb`, `placeholder-text`, `unresolved-glossary`, `unresolved-extref`, `unresolved-link`, `unresolved-anchor`, `filepath-missing`, `filepath-outside`, `filepath-secret`, `filepath-line`, `path-in-code-span`, `image-outside`, `unknown-meta-key`, `accent-unknown`, `style-unknown`, `translation-anchor-drift`, `kit-invalid`, `json-parse-failed`, `source-not-utf8`, `data-shape`, `chart-grid-flattened`, `chart-field-unused`, `table-show`, `table-marker`","Süreç ya da geçmiş göndermesi içeren metin (round-N, vN-review, fixed-in-round; kit yalnızca güncel davranışı belgeler) — paragrafta da, türü belirtilmiş yükte de, HTML adacığının içinde de; çünkü adacık, okurun içinden gördüğü bir işaretlemedir. Konusu doğrudan bir geçmiş olan sayfa — düzelttiği turu anan bir rapor, bir denetim, bir değişiklik günlüğü — ön bilgisinde `documents_history: true` bildirir ve yalnızca bu kuraldan muaf tutulur; diğer bütün denetimler ona da uygulanır. Hâlâ yer tutucu taşıyan metin (`TODO`, `TBD`, `FIXME`, `XXX`, `lorem ipsum` ya da doldurulmamış bir `{{ }}` şablonu) — paragrafta da, türü belirtilmiş yükte de, HTML adacığının içinde de; çünkü bir adım gövdesi de, bir kart da, bir `<div>`'in etiketleri arasındaki metin de yazarın yazdığı metindir. `<pre>` ya da `<script>` gövdesi değildir: orası koddur ve bir örnekteki `// TODO: implement` satırı örneğin kendisidir. Kod aralığı içindekiler geride bırakılmış değil ADI ANILAN belirteçtir, bu yüzden bildirilmez; bu satır da kendi dördünü öyle yazıyor. Projenin `kit.json` dosyasında etkinleştirdiği alanlara göre çözülemeyen sözlük terimleri ve dış kaynaklar — o alanların merkezi kayıt dosyaları artı projenin `kit.json` içindeki kendi eklemeleri; çalışma zamanının aradığı küme de budur. Projenin etkinleştirmediği bir alandaki terim ya da hiç `domains` bildirilmemişken herhangi bir kayıttaki terim, doğru yazılmış bir göndermeye yazım önerisi yerine eklenecek alanın adıyla bildirilir. HTML adacığı içindeki öğe biçimi — nitelenmiş bir göndermenin yazıldığı `<glossary-term term=\"…\" in=\"…\">` — de kendi satırında okunur; projenin ne etkinleştirdiği ne de giriş eklediği bir alanı adlandıran `in`, bulunamayan terim olarak değil, tam olarak bu durum olarak bildirilir. Sayfaya göre var olmayan bir dosyayı ya da işaret ettiği sayfada başlık kimliği bulunmayan bir `#parça` adresini gösteren bağlantı veya görsel. O yolda dosya bulunmayan ya da proje kökünün dışına çıkan bir `#f/` dosya göndermesi — sayfa, önizlediği dosyaların baytlarını içinde taşır; projenin dışına uzanan bir gönderme bunları yayımlamış olurdu, bu yüzden o rozet yalnızca kopyalanabilir bir yol gösterir. Gizli bilgilerin tutulduğu bir dosyayı (`.env`, `*.pem`, `id_rsa`, `credentials.json`) adlandıran gönderme: içeriği, üretilen her sayfada yer alırdı. Satırı dosyanın sonunu aşan, aralığı başladığı yerden önce biten ya da satırı olmayan bir dosyada (bir görselde) satır adlandıran `#f/yol:120` veya `#f/yol:120-140` göndermesi — rozet dosyayı açar, ama hiçbir satırı işaretlemez. Gerçekten var olan bir dosyayı adlandıran kod aralığı — okurun sayfadan çıkıp o dosyayı araması gerekir; oysa `#f/` rozeti üstüne gelince önizler, tıklayınca açar ve yolu kopyalar. Yalnızca AYIRICI taşıyan aralıklar değerlendirilir, bu yüzden düz bir `kit.json` — bir cümlenin OKURA oluşturmasını söylediği dosya — rahat bırakılır; `oku check --fix` ise hepsini yeniden yazar. Kitin tanımadığı bir ön bilgi anahtarı; en yakın tanıdığı anahtarla birlikte bildirilir. Düz bir sözcük olan ve ne kitin ayarladığı yedi belirteçten ne de bir CSS renk adından olan bir `accent:` değeri — tarayıcı onu çözemez, sayfa da varsayılan vurgu rengini korur; yalnızca düz sözcükler değerlendirilir, çünkü onaltılık bir değeri ya da `rgb(...)` biçimini okumak tarayıcının işidir. Sayfada ya da `kit.json` içinde verilmiş, kitte bulunmayan bir `style`: yok sayılır; sayfa ağacının stiline, o da yoksa öntanımlı stile döner. Sayfanın bir dilinde bulunup çevirisinde bulunmayan başlık kimliği — dil düğmesi okurun parça adresini karşıya taşıdığı için, okuru içinde derinlemesine gezdiği sayfanın en başına düşürür. Proje kökünün dışındaki gerçek bir dosyaya çözümlenen görsel, `<img src>` ya da `srcset` adayı — tek dosyalık sayfa gösterdiği her şeyin baytlarını içinde taşır, yani bu gönderme projenin dışındaki bir dosyayı sayfayı alan herkese vermiş olurdu; bu yüzden iki derleme ağacı da onu taşımaz. Kitin okumadığı bir `kit.json` anahtarı — tanıdığı en yakın anahtarla birlikte bildirilir — ya da şemanın kabul etmediği biçimde bir değer. O dosyadaki her ayar arkasında bir varsayılanla okunur; bu yüzden `personalization` yerine `personalisation` yazmak hiçbir yerde hata üretmez, yalnızca ağaçtaki bütün okur yer tutucuları sessizce boş kalır — ne komut satırında, ne tarayıcı konsolunda, ne de `--strict` altında bir şey söylenir. Anahtarları `oku spec kit` yazdırır. Ayrıştırılamayan bir `.json` dosyası. Ayrıştırılamayan bir dosyanın biçimi sınanamaz; oysa bir `.json` dosyasının sayfa olup olmadığına biçimi karar verir. Bu yüzden, bilinebilen iki durum dışında uyarıdır: dosya `kit.json` ise — orada sözleşmeyi ADIN kendisi kurar ve bozuk bir dosya, ağacın vurgu rengini, alanlarını, dillerini ve okur yer tutucularını sessizce varsayılana döndürür; ya da yanında aynı gövde adına sahip bir `.html` taslağı duruyorsa — kitin belgelediği yazım eşleşmesi budur, dolayısıyla dosya bir sayfadır ve o sayfa derlemeden düşmüştür. Aynı tarama artık `oku build` içinde de çalışır: önceden çalışmıyordu ve bozuk eski bir sayfa, siteden, gezinti ağacından, listeden ve arama dizininden düşerken derleme temiz bir onay yazdırıyordu. UTF-8 olmayan bir sayfa kaynağı: okunamaz, bu yüzden sayfa derlemeden düşer — önceden kod çözme hatası bütün okuyuculardan kaçıyor ve denetimi ya da derlemeyi bir hata dökümüyle bitiriyordu. Satırlarının hepsi başlık kadar hücre taşımayan ya da sütun sayısı yükteki `headers` ile tutmayan bir `src` dosyası. Ortak ölçeğin bir paneli düz çizgiye çevirdiği grafik ızgarası: panelin kendi aralığı ortak aralığın %4'ünün altındadır ve birimleri farklı paneller buna yol açar. Onlar için `\"scales\":\"separate\"`, düz panel bilerek istendiyse `\"scales\":\"shared\"` yazın. `show` yazılmış ama taşıdığı çizilemeyen tablo sütunu: `\"bar\"` altında bir sözcük ya da ikinci bir birim, `\"line\"` altında sayı listesi olmayan bir hücre, başlığı `\"line\"` demeyen bir liste; hücre metin olarak kalır. Düz bir tablonun hemen üstünde olmayan ya da `<!-- oku-table: plain -->` dışında bir şey yazan `oku-table` yorumu: hiçbir işe yaramaz ve sayfada görünür."],["**uyarı** · markdown","`ambiguous-hr`, `heading-level-skip`, `heading-too-deep`, `indented-code`, `lazy-continuation`, `undefined-footnote`, `undefined-link-reference`, `code-lang-missing`, `code-info`, `image-pair`, `image-pair-shape`","Metin satırının hemen altındaki `---`: CommonMark'ta setext başlık, kitte yatay çizgi — öncesine boş satır koyun. Bir düzey atlayan başlık (`##` ardından doğrudan `####`); bu, ekran okuyucular ve sayfa içi içindekiler için ana hattı bozar. Boş satırdan sonra gelen dört boşluk girintili blok; CommonMark bunu kod bloğu, kit ise paragraf okur. `>` işareti olmadan sürdürülen alıntı satırı. Sayfada tanımı bulunmayan bir `[^id]` ya da `[label]` göndermesi — düz metin olarak işlenir, başka hiçbir işaret vermez. Kitin taşımadığı bir Prism dil bilgisini adlandıran çit: otomatik yükleyici, kitin yanındaki bileşenleri gösterir ve tek bir dil için CDN'ye geri düşemez, bu yüzden blok düz metin olarak işlenir. `oku build` ve `oku vendor`, bir ağacın kullandığı dil bilgilerini kendiliğinden indirir; geriye bunu yapamadıkları durum kalır — ağ yoktur ya da ağaç derlenmeden önce denetlenmiştir. Hiçbir dil bilgisine karşılık gelmeyen bir ad (```text) bildirilmez: kit artık onları istemiyor, dolayısıyla bir bedelleri de yok. `####` düzeyinden derin bir başlık (`heading-too-deep`): ana hat, içindekiler ve şerit orada durur. Kendisinde olmayan satırlardan söz eden bir kod bloğu: sonu aşan işaretli satırlar, içinde hiç `+` ya da `-` bulunmayan bir `diff lang=…`, olmayan bir satırı ya da metni gösteren açıklama, bir harfi yanlış anahtar (`titel=`). Aralarında boş satır olduğu ya da biri etiketsiz kaldığı için çift olarak açılmayacak `Önce |` / `Sonra |` etiketli resimler ve iki resminin biçimi farklı olan bir çift."],["**uyarı** · sunum","`redundant-meta`, `prose-only-section`, `island-hand-styled`, `diagram-unknown-token`, `diagram-syntax`, `group-of-one`, `figure-restates-headings`, `hand-written-chrome`, `autoplay`, `facts-too-many`, `facts-unreadable`, `facts-repeat-cover`","Bir başkasını yineleyen alan (`summary` metnini olduğu gibi taşıyan `subtitle`, `date` değerini taşıyan `updated`). Göze hitap eden hiçbir şey içermeyen, üç ya da daha çok paragraflık bölüm — tablo, grafik, şema, kart ızgarası ya da kod bloğu yok; bilgi kutusu sayılmaz. Kitin sınıfları ve CSS değişkenleri üzerine kurulmak yerine sabit renkler ya da kendi `<style>` bloğunu taşıyan HTML adacığı. Bu kitin tanımlamadığı bir `var(--token)` değerini adlandıran mermaid biçem satırı — kit, çözülemeyen bir belirteci yazıldığı gibi bırakır, bu yüzden Mermaid `var(` ile karşılaşır ve şeklin tamamı ayrıştırma hatası kartına dönüşür; olağan nedeni, sayfanın kurulu araçtakinden daha yeni bir kite göre yazılmış olmasıdır. Kitin yanındaki mermaid'in yazıldığı gibi okuyamadığı bir satır; üç biçimi var ve her biri tarayıcıda ölçüldü: bir yol gibi eğik çizgiyle başlayan akış diyagramı etiketi (`G[/giris]` — `[/` eğik bir kutu açar ve `/]` ile kapanmalıdır; tırnağa alın: `G[\"/giris\"]`); sıralama diyagramı ya da zaman çizelgesi metnindeki `;`, deyimi bitirir (`,` ya da `#59;` yazın); aynı metindeki yalın bir `#` ise metni hata vermeden orada keser, okur yalnızca öncesini görür (`#35;` yazın). İlk ikisi hiçbir şey çizmez; `oku check` mermaid'i çalıştıramadığı için bunları daha önce yalnızca derlemeden sonra çalışan `oku verify` görüyordu. Tek üyeyle kullanılmış karşılaştırma ızgarası / adım akışı / KPI ızgarası / grafik ızgarası; oysa bu yapı taşlarının bütün işi üyeler arasındaki ilişkidir. Düğüm etiketleri sayfanın kendi bölüm başlıkları olan bir şema. Kitin her sayfa için zaten çizdiği bir öğeyi — `<page-chrome>`, `<page-toc>`, `<main>`, `<body>` — yeniden yazan adacık (`hand-written-chrome`) ve kendiliğinden oynayan `<video>` ya da `<audio>` (`autoplay`). Bir kapakta beşten çok `facts` bilgisi, `facts` içinde adı ya da değeri olmayan bir parça (kapak onu dışarıda bırakır) ve kapağın kendi bulduğu okuma süresini ya da son güncelleme tarihini yineleyen bir bilgi."],["**uyarı** · sunum","`diagram-step-path`, `diagram-steps-type`","Bir şemanın çizimde karşılığı olmayan `steps` alanı. İlki, Mermaid kaynağında bulunmayan bir kutuyu, oku ya da ileti numarasını anan `path` değeridir; en yakın ad da söylenir. İkincisi, pasta ya da gantt gibi izlenecek yolu olmayan bir türde yazılmış `steps` alanıdır: cümleler liste olarak çizilir, hiçbir şey yanmaz."],["**bilgi**","`code-no-language`, `no-summary`, `html-island`, `empty-table`, `hand-set-derivable`, `accent-divergence`, `filepath-not-carried`","Dili bildirilmemiş kod blokları. meta.summary alanı olmayan sayfalar. HTML adacıkları (kitte işlenirler, dış markdown görüntüleyiciler bunları atar). Başlıkları olan ama satırı olmayan tablo. Derlemenin kendi türettiği bir alanın elle doldurulmuş olması. Aynı dizindeki üç ya da daha çok sayfanın, kit.json'da öntanımlı bir değer yokken farklı vurgu renkleri seçmesi. Sayfanın içinde taşınamayacak kadar büyük bir `#f/` dosyası; rozet dosyayı adlandırır ve yolunu kopyalar, önizleme sunmaz."],["**hata** / **uyarı** · matematik","`math-invalid`, `math-unknown-command`","KaTeX'in çizemeyeceği bir formül, ister ```math çitinde ister cümle içinde `$…$` olarak, satırıyla bildirilir: dengelenmeyen süslü ayraçlar, yanlış ortamı kapatan bir `\\end`, `\\right`'ı olmayan bir `\\left`, boş bir formül (hata; formül yerinde hata olarak çizilir). KaTeX'in tanımadığı bir komut, örneğin `\\Q` ya da `\\eqref` (uyarı; liste sabitlenmiş KaTeX sürümünün içinden okunur). Formülün içinde `\\newcommand` ile tanımlanan komutu denetim de tanır."],["**hata** · çapraz başvuru","`xref-dangling`","Kendi sözcüğü olmayan bir bağlantı, `[](#id)`, bu sayfadaki hiçbir şekle, tabloya ya da başlığa varmıyor. İşleyici böyle bir bağlantıyı \"Şekil 3\" ya da bölümün başlığıyla doldurur; gösterecek bir şey yoksa cümlede `#id` görünür. Bir şeklin `id` değeri başlık kimlikleriyle aynı ad alanındaki bir çapadır, bu yüzden ikisinin çakışması `duplicate-anchor` olur."],["**uyarı** · kaynaklar","`citation-dangling`, `reference-unused`, `reference-duplicate`","Sayfanın `oku-references` çitinde hiçbir kaynağa varmayan `[@id]` atfı (`citation-dangling`; düz metin olarak çizilir), hiçbir atfın anmadığı listelenmiş kaynak (`reference-unused`) ve iki kaynağa verilmiş tek kimlik (`reference-duplicate`; ilki geçerlidir)."]]}
```

### Grafikler: kodların anlamı {#chart-codes}

| Kod | Yakaladığı |
|---|---|
| `chart-date-invalid` | Bir x/y grafiğinde `x` değerlerinin bir bölümü tarih, bir bölümü değil; ya da takvimde olmayan bir tarih var. Hata. |
| `chart-log-nonpositive` | `y_scale` `log` ve bir değer sıfır ya da altında. Hata. |
| `chart-forecast-invalid` | `forecast_from` eksende bir yer değil ya da arkasında nokta bırakmıyor; ya da bir noktada `lo` ile `hi` alanlarından yalnız biri var. Hata. |
| `chart-highlight-unknown` | `highlight`, grafikte olmayan bir şeyi adlandırıyor. Hata; en yakın ad da söylenir. |
| `chart-note-unplaced` | `annotate` içindeki bir not, olmayan bir barı ya da eksende yeri olmayan bir x değerini gösteriyor. Hata: not çizilmez. |
| `chart-field-unused` | `y_scale`, `forecast_from`, `highlight` ya da `annotate`, onu çizmeyen bir türde yazılmış. Uyarı. |

> [!TIP] oku beceri akışına eklemek
> Bir HTML çıktısını bitti saymadan önce oku check --strict çalıştırın. Bulguları programla işlemek için --json kullanın. Denetleyici, kendiliğinden doğrulama döngüsünün en hızlı adımıdır — tarayıcı gerekmez.
>
> Sunum kuralları, bilgilendirmenin bunları düz metin olarak taşımak zorunda kalmaması için var. Bir kılavuza yazılmış biçem kuralı zamanla çürür, çünkü göz ardı edildiğinde hiçbir şey başarısız olmaz; denetleyicinin uyguladığı kural çürümez. Burada yalnızca karara bağlanabilir olan yarısı yaşıyor — şemanın asıl noktayı taşıyıp taşımadığı hâlâ okurun sorusu.

## oku serve {#serve}

Proje kökünde yerel HTTP sunucusu. Sayfa başına .html taslaklarını, site-manifest.json ve llms.txt dosyalarını her istekte bellekte üretir — kaynak dizini temiz kalır. 9876'dan başlayarak ilk boş kapıyı seçer.

```bash
oku serve

# ✓ Serving /path/to/your-project on http://localhost:9876
#   Stop with Ctrl-C.
#
#   HTML files:
#     http://localhost:9876/docs/index.html
#     http://localhost:9876/docs/reference.html
#     ...
```

- İçinde bulunduğu dizinden yukarı doğru yürüyerek docs/_oku dizinini barındıran klasörü bulur ve oradan sunar. Projenin herhangi bir yerinden çalıştırabilirsiniz.
- 9876–9900 aralığındaki ilk boş kapı. 9900'de durur (hepsi doluysa hata verir). `--port N` bunun yerine tam olarak N'de sunar; N'yi başka bir şey tutuyorsa 75 ile çıkar.
- Yanındaki .json ya da .md dosyalarından /<docs>/<name>.html taslaklarını anında üretir; site-manifest.json ve llms.txt için de aynısını yapar. Dosya sistemine hiçbir şey yazılmaz.
- Pagefind serve tarafından kurulmaz. Tam metin arama gerekiyorsa önce oku build çalıştırın; aksi hâlde serve sayfa içi çapa aramasına düşer.
- Bulduğu ilk HTML dosyasını öntanımlı tarayıcıda açar. Durdurmak için Ctrl-C.

> [!TIP] Neden file:// değil de HTTP
> Tarayıcılar yerel dosyalara HTTP'den farklı kurallar uygular — sembolik bağ çözümü, fetch ve ES modül içe aktarmaları file:// üzerinde sessizce başarısız olur ya da tutarsız davranır. Yerel HTTP sunucusu bunu aşar. macOS'ta bir file:// adresi açmak ayrıca <live-snippet> içindeki iframe kum havuzu için önemli olan bazı aynı-kaynak kurallarını devre dışı bırakır. Her zaman sunucudan açın.

> [!NOTE] İsteğe bağlı bayraklar
> <strong>--no-watch</strong> dosya sistemi izleyicisini ve canlı yenilemeyi kapatır (yalnızca durağan sunum).<br><strong>--no-search</strong> başlangıçtaki arka plan Pagefind dizin üretimini atlar. İkisi de öntanımlı olarak açıktır, böylece geliştirme döngüsü zengin olur; daha hafif bir serve isterseniz kapatın.<br><strong>--no-open</strong> tarayıcıya dokunmaz: öntanımlı olarak serve, başlatıldığı yere en yakın sayfayı açar; bu, arka planda ya da bir araç tarafından başlatılan bir sunucu için yanlıştır.<br><strong>--host</strong> bağlanılacak adrestir ve öntanımlı değeri <code>127.0.0.1</code>, yani yalnızca bu makine. Sunucu proje kökünü olduğu gibi paylaşır; bu yüzden <code>--host 0.0.0.0</code> (önizlemeyi telefonda açmak için) kökün altındaki her dosyayı, makinenize erişebilen herkese parolasız okunur kılar. Başlangıç satırı gerçekten bağlanılan adresi yazar.<br><strong>--port</strong> sunulacak tek kapıyı belirtir. Verilmezse serve 9876'dan başlayarak ilk boş kapıyı alır; verilirse dolu bir kapıda bir üstüne kaymaz, 75 ile çıkar: kapıyı belirten — onu yoklayan bir geliştirme panosu, ilk projenin kapısından uzak tutulan ikinci bir proje — oraya bakmaktadır.

## oku preview {#preview}

Bir sayfayı bir düzenleyicinin önizleme paneli için çizer ve nereye yazdığını JSON olarak basar. Sayfa oku build ile aynı tek dosyalık derlemeden geçer, yani panel derlemenin ürettiğini gösterir. Markdown stdin'den gelebilir, çünkü bir düzenleyicinin tamponu çoğu zaman diskteki dosyanın önündedir. Bu komutu [IntelliJ eklentisi](#f/ide/intellij/README.md) çalıştırır.

```bash
oku preview docs/guide.md --out /tmp/oku-preview --theme dark

# {"protocol": 6, "html": "/tmp/oku-preview/3f2a9c1b7d4e/guide.html",
#  "page": "/tmp/oku-preview/3f2a9c1b7d4e/guide.json", "shell": "9c41e07a2b5d3f18",
#  "root": "/path/to/project/docs", "out": "/tmp/oku-preview/3f2a9c1b7d4e",
#  "ms": {"convert": 47, "manifest": 60, "standalone": 21}, "notes": []}
```

- Sayfanın ağacı, sayfa ile proje kökü (en yakın .git) arasındaki en yakın kit.json'un dizinidir; yoksa sayfanın kendi dizini. Bir ağacın bütün sayfaları --out altında tek bir alt dizine yazılır; böylece site ağacının bağlantıları aynı ağaçtan çizilmiş sayfalara ulaşır.
- Yol bir .html kabuğu da olabilir: oku init'in yazdığı index.html ya da bir sayfanın kendi kabuğu. Kabuk, yanındaki sayfayı kaydedildiği haliyle gösterir (index.html için index.md). Yanında sayfa olmayan bir index.html ağacın giriş sayfasıdır: çalışma zamanının manifestten çizdiği sayfa listesi, oku build'in oraya koyduğu da odur. Giriş sayfasının sayfa JSON'u yoktur; page null döner ve düzenleyici onu yeniden yükler.
- --stdin markdown'u dosya yerine stdin'den okur. Geçerli kit.json'u, sayfanın dilini, git tarihini ve #f/ başvurularının nereden çözüleceğini yine yol belirler.
- --theme light ya da dark ilk boyamanın temasıdır; verilmezse okuyucunun sistem ayarı geçerlidir. Sayfa yeniden yüklendiğinde kaydırma konumunu korur.
- page, HTML'in satır içinde taşıdığı sayfa JSON'udur ve HTML'in yanına yazılır. Her bloğun kaynakta nerede başladığını da söyler; sayfa yanındaki düzenleyiciyi bununla izler ([OkuRenderer.scrollToLine](reference.tr.md#source-lines)). Derlenmiş bir sayfa bunu taşımaz. shell, HTML'in taşıdığı diğer her şeyin parmak izidir: kit, manifest, kit.json paketi, dil tablosu, bağlantı verilen .md dosyaları, tema, başlık. html'i ve shell'i aynı olan iki çizim yalnızca sayfada ayrışır; böylece ilkini gösteren bir düzenleyici ikincinin page'ini [OkuRenderer.update](reference.tr.md#update-in-place)'e verebilir, o da düzenlemenin dokunmadığı her bloğu ve okurun yerini korur. shell farklıysa yeniden yükleme gerekir.
- Manifest, oku serve'ün yalnızca bu makineye bağlıyken yaptığı gibi ağacın mutlak yolunu taşır; dosya görüntüleyici tam yolu böyle gösterir. Önizleme bu makinedeki bir düzenleyici için yazılır; dizinini kimseyle paylaşmayın.
- notes, derlemenin taşıyamadıklarını içerir (satır içi sınırını aşan bir görsel, proje dışında bir dosya). Sayfa hiç çizilemiyorsa çıkış kodu 1'dir ve nedeni stderr'e yazılır: ne .md ne de bir .html kabuğu, yanında sayfası olmayan bir kabuk, dosya yok ya da UTF-8 değil.

> [!NOTE] Sürekli çalışan kip: --serve
> <strong>--serve</strong> bütün bir düzenleme oturumu boyunca tek bir süreç tutar: stdin'den satır başına bir JSON istek, stdout'a satır başına bir JSON yanıt; stdin kapanınca çıkar. İlk satır bir selamlamadır, <code>{"protocol": 6, "oku": …, "kit": …, "fences": {…}, "inline": {…}, "snippets": […], "front_matter": …, "admonitions": {…}}</code>; böylece bir düzenleyici anlaşamadığı bir oku'yu reddedebilir. <code>fences</code> her <code>oku-*</code> bloğunu gövdesinin JSON şemasına eşler; şemalar --out altına yazılır ve bir düzenleyici bloğu yazılırken tamamlayıp doğrulayabilir. <code>inline</code>, başlık çapası olmayan bağlantı öneklerini adlandırır (<code>#f/</code>, <code>#g/</code>, <code>#x/</code>). <code>snippets</code>, bir düzenleyicinin ekleyebileceği her bileşeni listeler: her blok türü ve her grafik türü için bir tane, <code>{tag, type, body}</code>; gövde oku spec'in bastığı örnektir, her anahtar ve her kayıt ayrı satırda. <code>front_matter</code> bir sayfanın front-matter'ı için JSON şemasıdır; anahtarları ve açıklamaları oku spec front-matter'ın bastıklarıdır. <code>admonitions</code>, renderer'ın çizdiği her <code>&gt; [!TÜR]</code> uyarısını ne işe yaradığıyla eşler. İstek <code>{"id", "path", "text"?, "theme"?}</code> biçimindedir (<code>text</code> yoksa dosya okunur); yanıt aynı <code>id</code> ile tek sayfalık sonuçtur ya da <code>{"id", "error"}</code>, ve hatalı bir istek oturumu bitirmez. <code>"check": true</code> taşıyan bir istek çizmek yerine denetler ve <code>{"id", "issues", "ms"}</code> döndürür: sayfa o metni taşısaydı oku check'in onun için bildireceği bulgular; her biri <code>{severity, code, where, message, line?}</code>. Ağacın geri kalanı diskten okunur, çünkü bir sayfanın bazı bulguları başka sayfalarla ilgilidir — bir bağlantının beklediği çapa, bir çevirinin özgün sayfası — ve şemaya göre yalnızca sayfanın kendisi doğrulanır; bir denetimin bedelinin çoğu odur. <code>"registry": true</code> taşıyan bir istek <code>{"id", "glossary", "extrefs"}</code> döndürür: sayfanın <code>#g/</code> ile adlandırabileceği her terim ve <code>#x/</code> ile adlandırabileceği her dış kaynak, her biri <code>{term, domain, def}</code>, tanımı sayfanın dilinde. Bu, oku check'in sayfanın bağlantılarını çözdüğü kümenin ta kendisidir; yani bunları öneren bir düzenleyici yalnızca denetimin kabul ettiğini önerir. Yanlarındaki <code>pages</code>, sayfanın <code>parent:</code> alanının adlandırabileceklerini listeler: <code>{id, title}</code>. <code>"fix": true</code> taşıyan bir istek <code>{"id", "text", "moved"}</code> döndürür: metnin oku check --fix'ten sonraki hali. Tampon önce kendi ağacı içinde denetlenir ve yalnızca denetimin bildirdiği şey yeniden yazılır. <code>"anchor": "setup"</code> taşıyan bir istek <code>{"id", "line"}</code> döndürür: kimliği o olan başlığın kaynaktaki satırı, yoksa <code>null</code> — <code>other.md#setup</code> bağlantısını izleyen bir editör için; o editör dosyanın başına değil, başlığa inmelidir. Kimlikler, oku check'in bir bağlantının <code>#parça</code>sını yargıladığı kimliklerdir; aynı kimliği taşıyan iki başlıktan ilki. Ağacın manifesti istekler arasında saklanır ve ağaçtaki bir dosya değişince yeniden hesaplanır — ağacın okura gösterdiği hiçbir şeyi değiştirmeyen bir kaydetme onu korur, yani kaydetmek shell'i değiştirmez — ve ilkinden sonraki her çizim ağacın değil yalnızca sayfanın bedelini öder: bu reponun belgelerinde yaklaşık 25 ms, tek seferlik bir çalıştırmanın çoğu Python'u başlatmaya giden yaklaşık 200 ms'sine karşı.

## Bağımlılıklar {#optional-deps}

Biri zorunlu, biri isteğe bağlı.

```oku-compare-grid
{"cards":[{"t":"jsonschema — sayfa doğrulaması, zorunlu","b":"Temel `dependencies` listesinde bildirildiği için kurulu her oku onu taşır. Bir zamanlar isteğe bağlıydı ve sonucu şu oldu: `oku check` bir sayfayı temiz ilan ederken o sayfanın üç bloğu boş alan olarak işleniyordu — kurulu araçta jsonschema yoktu, şema geçişi sessizce boşa döndü ve yalnızca yapısal denetimler çalıştı. Sessiz geçiş dalı, bunu hâlâ atlayabilen tek yol için duruyor: uv olmadan `python3 bin/oku`. Orada build bir ipucu yazar ve doğrulamayı geçer. `oku check` ise geçmez: başarısız olur ve şema geçişinin çalışmadığını söyler — `--json` ile de, `oku preview --serve` üzerinden bir editörün tampon denetiminde de; çünkü ikisi de boş bir bulgu listesini \"temiz\" diye okur.","verdict":"neutral"},{"t":"pagefind — arama dizini, isteğe bağlı","b":"`search` ek paketi (`oku[search]`) kendi ikili dosyasını getiren `pagefind[bin]` paketini çeker — brew, npm ya da npx gerekmez. PATH üzerindeki bir `pagefind` ya da `npx pagefind` de çalışır; build önce paketle gelen ikiliyi, sonra PATH'i, sonra npx'i dener. Hiçbiri yoksa: arama düğmesi yine görünür ama tıklandığında \"Search index not found\" der. Biri varsa: build, dist/site/ altına ~50–100 KB'lık bir pagefind/ dizini ekler.","verdict":"neutral"}]}
```

## Kurulum ve çalıştırma {#future}

Sık sorulduğu için burada duruyor.

CLI'yi çağırmanın iki yolu var.

### uv ile kurulu {#installed-via-uv}

```bash
./ctl deploy   # oku deposunda
# Now `oku` is on PATH globally:
oku serve
```

oku'yu bir konsol betiği olarak kurar. Tekerlek paketi chrome.{css,js}, schema/, glossary/ ve extrefs/ dosyalarını oku/assets/ içine, başlangıç şablonlarını da oku/templates/ altına koyar; böylece init ve build her şeyi bir git yerleşimi olmadan bulur.

### Kurulum olmadan ağaç içinde {#in-tree-without-install}

```bash
uv run bin/oku serve
# Or plain python3 — both work:
python3 bin/oku serve
```

[`bin/oku`](#f/bin/oku), `src/` dizinini sys.path'e ekleyip `oku.cli.main()` çağıran ince bir ara katmandır. PEP 723 satır içi üstverisi, uv ile çağrıldığında jsonschema'yı geçici bir sanal ortama çeker.
