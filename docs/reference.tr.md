---
title: Başvuru
eyebrow: Başvuru
subtitle: Bir yazarın ihtiyaç duyduğu her şey tek sayfada — proje kurulumu, sayfa anatomisi, her yapı taşının JSON biçimi ve canlı örneği, sayfa başına üstveri, derleme çıktıları.
date: 2026-05-18
order: 20
facts: Yazım=Markdown; Sonuç=HTML; Denetim=oku check
summary: Proje kurulumu, sayfanın biçimi, JSON şekli ve canlı örneğiyle her yapı taşı, üstveri, derleme çıktıları.
---

> [!TLDR]
> Projeyi bir kez kurun, sonra markdown sayfaları yazın. Bir sayfa, ön bilgi ile bir markdown gövdesinden oluşur; kitin her yapı taşı, içinde tek bir JSON nesnesi taşıyan `oku-*` türünde bir kod bloğudur. Bu sayfa yapı taşlarını (satır içi, düzyazı, vurgu, yerleşim, görsel) JSON biçimleriyle, sayfa başına üstveriyi ve derleme çıktılarını anlatır.
>
> - Kurulum · oku init, _oku sembolik bağını ve bir index.html iskeletini oluşturur. Proje başına bir kez.
> - Sayfa · ön bilgi (title, summary, order, parent) + bir GFM gövdesi; her `## Başlık {#id}` bir bölüm açar. Eski JSON sayfalar çizilmeye devam eder; oku migrate birini markdown'a çevirir.
> - Satır içi · glossary-term, ext-ref, code, em, strong, link
> - Düzyazı · paragraph, heading, list, code, annotated-code
> - Vurgu · callout, insight, info-tip
> - Yerleşim · tldr, kpi-grid, table, compare-grid, step-flow
> - Görsel · chart (scatter / line / area / bubble / quadrant / bar / stacked-bar / grouped-bar / donut), diagram, live-snippet
> - Derleme · oku build → dist/standalone/ (tek dosyalar) ve dist/site/ (+ manifest, llms.txt, Pagefind)

## Proje kurulumu {#setup}

Proje başına bir kez yapılır. Sayfaların _oku/chrome.js ve kardeşlerine hiçbir şey kopyalamadan başvurabilmesi için kiti bağlar.

```bash
cd path/to/your-project/docs
oku init     # creates _oku symlink + index.html in cwd

# Optional: drop a starter page into the docs root
# (The starter pair ships inside the html_doc package — for a
# git checkout it lives at src/html_doc/templates/starter.json.)

cd ..
oku serve    # http://localhost:9876 with live reload
```

init'ten sonra projenizde kit deposunu gösteren bir `docs/_oku/` sembolik bağı bulunur. Her sayfa kite `<script src="_oku/chrome.js">` ve `<link href="_oku/chrome.css">` üzerinden başvurur — kopya yok, sürüm kayması yok. Kiti tek yerde güncelleyin, bütün projeler onu alsın.

> [!NEUTRAL] kit.json — projenizi tanımlayın
> Her projenin docs/kit.json dosyası hangi sözlük alanlarının etkinleşeceğini, tercih edilen dili ve projeye özgü sözlük ya da ext-ref değişikliklerini belirler. Kit başlangıç alanlarıyla gelir (data-platforms, web, ai-llm) — hangisi işinize yarıyorsa onu seçin. Alan seçimini ayrıntısıyla sözlük sayfası anlatır.

## Bir sayfanın anatomisi {#anatomy}

Bir sayfa tek bir markdown dosyasıdır: YAML ön bilgisi, ardından GFM gövdesi. Eşgüdümde tutulacak başka bir şey yoktur — sarmalayıcı yok, içerik için derleme adımı yok, sayfanın başka bir biçimdeki ikinci kopyası yok. GitHub aynı dosyayı sıradan markdown olarak işler; kit ise kendi çerçevesiyle.

````markdown
---
title: Notum
summary: Sayfayı bir satırda anlatan özet.
order: 10
---

> [!TLDR]
> Burada bırakan okurun yanında götürmesi gereken şey.

## Genel bakış {#overview}

Düz metin; içinde *vurgu*, `kod` ve bir [bağlantı](other.md).

```oku-chart
{"type":"bar","rows":[{"label":"önce","value":31},{"label":"sonra","value":74}]}
```

*Bir şeklin hemen ardındaki eğik satır, o şeklin açıklamasıdır.*
````

Bu dosyadaki üç şey biçimin tamamıdır:

- **Ön bilgi üstveridir, içerik değil.** `title` zorunludur; çoğu sayfada yazmaya değen tek diğer alan `summary`dir. Gerisi [Sayfa başına üstveri](#metadata) bölümünde; kodun kendi okuduğu listeyi ise `oku spec front-matter` yazdırır.
- **`##` bir bölüm açar**, `{#id}` de o bölümün çapasını sabitler. Yazılmazsa kimlik başlıktan türetilir — başlık değişene ya da sayfa çevrilene kadar sorun çıkmaz; çünkü `slugify` ASCII dışını atar ve çevrilmiş bir başlığın aslının kimliğini birebir taşıması gerekir.
- **Yapı taşı, gövdesi tek ve derli toplu bir JSON nesnesi olan türlü çittir.** Listeyi `oku spec` verir; düz `mermaid` de çalışır, üstelik GitHub onu kendisi çizer.

> [!TIP] summary neden önemli
> `summary` dört yerde karşınıza çıkar: üzerine gelindiğinde page-nav ipucu, yapay zekâ tüketicileri için llms.txt site haritası satırı, Pagefind arama özeti ve kapak alt başlığı. Sayfanın ne içerdiğine odaklanan tek ve derli toplu bir cümle olsun — merak uyandıran bir tanıtım değil.

### Eski sayfalar: JSON {#json-pages}

Markdown biçiminden önce yazılmış bir sayfa süresiz olarak ve hiçbir bayrağa gerek kalmadan işlenmeye devam eder: v2 (`k` / `t` / `m` / `b`) doğrudan, v1 (`kind` / `title` / `blocks`) ise bellekteki bir uyarlayıcı üzerinden. İsterseniz `oku migrate <yol>` onu bir `.md` kaynağına dönüştürür — belirlenimcidir ve yerini aldığı `.json` dosyasını siler. Yeni sayfalar markdown olur; JSON yolu, hâlihazırda var olanlar içindir.

### Var olan markdown olduğu gibi girer {#markdown-sources}

docs kökünün altındaki her `.md` dosyası birinci sınıf sayfadır — site ağacında görünür, kitin içindekiler listesi ve çerçevesiyle işlenir, `oku check / build / serve` sırasında JSON sayfaların yanında sağ salim kalır. Kite geçmeden önce hiçbir şeyi dönüştürmeniz gerekmez; var olan Markdown belgeleri olduğu gibi girer.

#### Markdown → kit dönüşümü {#markdown-kit-conversion}

Her Markdown yapısı belirli bir kit bloğuna ya da satır içi düğüme karşılık gelir. Doğrunun kaynağı tablodur — satır sırası, dönüştürücünün ayrıştırma ağacında yürüdüğü sıradır.

```oku-table
{"headers":["Markdown","Şuna dönüşür"],"rows":[["YAML ön bilgi bloğu (`--- ... ---`)","`page.title` + `page.meta`"],["ATX başlık H1","`page.title`"],["ATX başlık H2","`section` (id başlıktan otomatik türetilir)"],["ATX başlık H3 / H4","etkin bölümün içinde `heading` bloğu"],["Şunları içeren paragraf: `**kalın**` / `*eğik*` / `~~üstü çizili~~` / `` `kod` `` / `[metin](url \"başlık\")` / `![alt](src)` / `<https://auto.link>`","`paragraph` + satır içi düğümler"],["Ters bölü kaçışı (`\\*`, `\\[`, `` \\` ``)","karakterin kendisi — vurgu tetiklenmez"],["Karakter göndermesi (`&amp;`, `&mdash;`, `&#8594;`)","çözülmüş karakter"],["Sert satır sonu (sonda iki boşluk ya da sonda `\\`)","paragrafın içinde `<br>`"],["Kaynak biçimli bağlantılar `[metin][etiket]` + `[etiket]: url`","satır içi bağlantı düğümü"],["Dipnotlar `[^id]` + `[^id]: …`","Numaralı üst simge + bir 'Dipnotlar' bölümü"],["Tanım listesi (`terim\\n: tanım`)","html-inline üzerinden `<dl>`"],["Satır içi HTML izin listesi (`a, code, em, strong, span, sup, sub, br, mark, kbd, samp, del, ins, abbr`)","html-inline olduğu gibi geçer"],["Çitli kod bloğu (` ```lang `)","`code` (dil korunur)"],["Çitli `mermaid` bloğu","`diagram` (kitin diyagram yapı taşıyla işlenir)"],["Sırasız ve sıralı listeler, iç içe","`list` (html-inline çocuklarıyla)"],["Alıntı bloğu (`>`)","solunda gri bir çizgi olan `<blockquote>`; tireyle başlayan son satır (`> — A. Okur`) sözün sahibi olur ve kendi satırında durur; bir GFM uyarısı (`> [!NOTE]`, `[!TIP]`, `[!WARNING]`, `[!CAUTION]`, `[!IMPORTANT]`, ayrıca kitin `[!TLDR]` biçimi) o türde bir `callout` olur"],["GFM boru işaretli tablo","`table`"],["Konu ayracı (`---`, `***`, `___`)","`<hr>`"]]}
```

> [!INFO] Göreli .md bağlantıları .html olarak yeniden yazılır
> Bir Markdown sayfasındaki `[genel bakış](other.md#section)`, işlenirken `other.html#section` olur; böylece .md sayfaları arasındaki bağlantılar .json sayfaları arasındakiyle aynı biçimde çalışır. Mutlak adresler (http, https, mailto), yalnızca parça gösteren başvurular (`#section`) ve mutlak yollar (`/x`) olduğu gibi geçer.

### Markdown görüntüleyicisi {#markdown-viewer}

Okuyucu tıkladığında hâlâ `.md` diyen bir bağlantı, dosyayı tarayıcının düz metin görünümüne bırakmak yerine kitin salt okunur görüntüleyicisinde açılır.

<div class="callout tip">
<h4>Deneyin</h4>
<p><a href="reference.tr.md">Bu sayfanın kendi Markdown kaynağını açın</a>. Bağlantı bir HTML adacığının içine yazıldığı için size hâlâ <code>.md</code> diyerek ulaşır — düzyazıya yazılmış göreli bir bağlantı <code>reference.tr.html</code> hâline getirilir ve sizi zaten okumakta olduğunuz sayfaya götürürdü.</p>
</div>

Görüntüleyici sayfanın üzerinde açılır ve pencereyi doldurur; sayfanın kendisi hiçbir yere gitmez. Dosyanın tam yolunu (tek tıkla kopyalanır), ön bilgideki `title` ve `summary` değerlerini, işlenmiş belgeyi ve baytları birebir tutan, kopyalama düğmeli bir **Kaynak** bölmesini taşır. **Dosyayı aç** dosyayı yeni sekmede açar: dosya bu ağacın bir sayfasıysa derlenmiş sayfası olarak, değilse dosyanın kendisi olarak. **Düzenleyicide aç** dosyayı VS Code, IntelliJ IDEA ya da Zed'e, her birinin kurulurken kaydettiği URL şemasıyla verir. Düzenleyiciyi sizin yerinize hiçbir şey seçmez: ilk seferde bir listedir, seçtiğiniz düzenleyici tek tıklık bir düğmeye dönüşür. Yalnızca dosyanın tam yolu bilindiğinde görünür (derleme ağacındaki bağımsız bir sayfada ya da yerel adrese bağlı `oku serve` altında), çünkü dosya ancak orada sizin diskinizdedir. IntelliJ yalnızca macOS'ta listelenir, `idea://` bağlantısının dosya açtığı tek platform odur; VS Code ise siz izin verene kadar yerel bir yolu açmadan önce sorar. Görüntülenen bir dosyanın içinden açılan dosya onun üzerinde açılır ve çubukta izlenen yol görünür: geri düğmesi (ya da Alt+Sol) bir önceki dosyaya, kaldığı yerden döner; yoldaki bir ada tıklamak doğrudan oraya götürür. Görüntülenen bir dosyanın içindeki `.md` bağlantısı, tarayıcının yapacağı gibi o dosyanın kendi yerinden okunur: bu ağacın bir sayfasıysa o sayfa açılır, başka bir dosyaysa görüntüleyicide üste açılır. Escape, arka perde ve kapatma düğmesi yolun tamamını kapatır.

Hangi bağlantıların oraya ulaştığı yukarıdaki yeniden yazma kuralından çıkar. Düzyazıya yazılan *göreli* bir bağlantı `.html` olur, çünkü o dosya bu ağaçta bir sayfadır ve sayfanın tamamı bir dosya görüntüleyicisini geçer. Yeniden yazmanın bile bile dokunmadıkları görüntüleyiciye gider:

```oku-table
{"headers":["Bağlantı","Okuyucuya nasıl ulaşır","Neyi açar"],"rows":[["düzyazıda `[plan](notes/plan.md)`","`notes/plan.html`","işlenmiş sayfayı"],["düzyazıda `[plan](/notes/plan.md)`","`/notes/plan.md`","görüntüleyiciyi"],["adacıkta `<a href=\"notes/plan.md\">`","`notes/plan.md`","görüntüleyiciyi"],["`[spec](https://example.com/s.md)`","değişmeden","öteki siteyi, yeni sekmede"]]}
```

Yalnızca düz sol tıklama sayılır. Cmd / Ctrl / Shift / orta tıklama, bir `target` ve `download` — hepsi *bana dosyayı ver, senin okuyuşunu değil* demektir ve tarayıcının davranışını korur.

**Görüntüleyici bir belgeyi işler, çalıştırmaz.** Dosya sayfaya ulaşmadan önce `<script>`, `on*` işleyicileri, `javascript:` hedefleri, çerçeve ögeleri (`iframe`, `object`, `embed`) ve `<link>` çıkarılır; görüntüleyici kaçının çıkarıldığını söyler ve Kaynak görünümü her baytı olduğu gibi tutar. `<style>` çıkarılmaz, sınırlandırılır: görüntüleyiciye bağlı tek bir CSS iç içe bloğuna sarılır, böylece belge kendi biçemini korur, `body`, `html` ya da `:root` adlarını kullanan bir kural ise hiçbir şeye ulaşmaz — o üçü okurun üzerinde olduğu sayfadır ve bağlantı verilen dosyadaki `body { display: none }` eskiden o sayfayı, geri almaya yarayacak hiçbir denetim bırakmadan boşaltıyordu. Bir *sayfadaki* HTML adası bundan etkilenmez, tüm yeteneğini korur: yazar onu kendi sayfasına yazmıştır. Bağlantı verilen dosya başka bir şeydir, fark da onu kimin gözden geçirdiğidir. Şema, grafik ve canlı parçacıklar her zamanki gibi çizilir; çünkü yükleri veri niteliğindeki `text/x-mermaid`, `text/x-code` ve `application/json` taşıyıcılarında gelir. Belgesinde canlı bir ada isteyen yazar, o belgeyi bir sayfaya dönüştürür.

Bir sayfanın yayımlandığı üç yol dosyaya farklı biçimde ulaşır; okuyucu hangisinin çalıştığını ayırt edemez:

```oku-table
{"headers":["Nereden açıldı","Dosya nasıl okunur"],"rows":[["`oku serve`","geliştirme sunucusundan çekilir"],["`dist/site/`","çekilir — derleme her `.md` kaynağını kendi `.html` dosyasının yanına kopyalar"],["`file://` üzerinden `dist/standalone/`","derleme sırasında HTML'e gömülen bir eşlemeden okunur"]]}
```

Derlemenin işin içine girmesinin nedeni `file://` durumudur: `file://` kökenli bir sayfa yanı başındaki dosyayı okuyamaz; bu yüzden `oku build`, sayfalarının bağlandığı her `.md` dosyasını, yazıldığı hâliyle href'i anahtar alarak içeri gömer. Derlemenin çözemediği bir bağlantı — eksik, ağacın dışında ya da 512K'dan büyük — okuyucunun karşısında hata vermek yerine derleme sırasında bildirilir.

> [!NEUTRAL] Her Markdown dosyası varsayılan olarak bir sayfadır
> README.md, CHANGELOG.md, CLAUDE.md, AGENTS.md, LICENSE.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md ve gezicinin ulaştığı diğer bütün `.md` dosyaları sayfa olarak görünür. Birini gizlemek için SKIP_DIRS listesindeki bir alt dizine taşıyın (`dist/`, `_oku/`, `.git/`, `.venv/`, `node_modules/`, `templates/`, `_internal/`).

## Düzyazı yapı taşları {#prose}

paragraph, heading, list, code — her düzyazı bölümünün dört yapı taşı. Birlikte kullanıldıklarında tipik içeriğin yaklaşık %80'ini karşılarlar.

### paragraph {#paragraph}

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"paragraph\", \"content\": [\n  \"Düz metin, içinde bir \",\n  { \"kind\": \"strong\", \"text\": \"kalın parça\" },\n  \" ve bir \",\n  { \"kind\": \"code\", \"text\": \"code\" },\n  \" aralığı.\"\n] }","lang":"json"},"output":"Düz metin, içinde bir **kalın parça** ve bir `code` aralığı."}
```

### heading {#heading}

Bir bölümün içindeki alt başlıklar. `level` 3 ya da 4 olur (h1 = sayfa başlığı, h2 = bölüm başlığı — ikisi de kendiliğinden üretilir). Kalıcı bağlantı için isteğe bağlı `id`; verilmezse başlıktan türetilir.

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"heading\", \"level\": 3, \"title\": \"Alt başlık\", \"id\": \"sub\" }","lang":"json"},"output":"### Alt başlık {#heading-sample-3}"}
```

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"heading\", \"level\": 4, \"title\": \"Alt alt başlık\" }","lang":"json"},"output":"#### Alt alt başlık {#heading-sample-4}"}
```

### list {#list}

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"list\", \"style\": \"bullet\", \"items\": [\n  \"Düz dizge öğesi.\",\n  [\"Ya da \", { \"kind\": \"code\", \"text\": \"inline\" }, \" düğümleri taşıyan bir dizi.\"]\n] }","lang":"json"},"output":"- Düz dizge öğesi.\n- Ya da `inline` düğümleri taşıyan bir dizi."}
```

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"list\", \"style\": \"numbered\", \"items\": [\"adım 1\", \"adım 2\", \"adım 3\"] }","lang":"json"},"output":"1. adım 1\n2. adım 2\n3. adım 3"}
```

### code {#code}

Kod blokları. `language` bilgilendirme amaçlıdır; işleyici iç `<code>` öğesine bir `language-*` sınıfı koyar, böylece Prism (CDN'den geç yüklenir) istendiğinde renklendirir. Çalışma zamanı ardından satır numaralı gri bir kenar sütunu ekler ve süslü parantez kullanan dillerde katlanabilir her bölgenin açılış satırına bir tıklama hedefi koyar. Bir `diff` bloğunda silinen ve eklenen satırların, kenarında kendi renginden bir çizgi olan kendi zemini vardır; sayfanın vurgu rengi ne olursa olsun değişmez. Satır başındaki `-` ya da `+` kalın yazılır.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"code\",\n  \"language\": \"python\",\n  \"source\": \"def hello():\\n    print('world')\"\n}","lang":"json"},"output":"```python\ndef hello():\n    print('world')\n```"}
```

Çitin bilgi satırı iki şey daha söyler. GitHub ikisini de yok sayar, yani kaynak orada da okunur. `title="src/rooms.py"` dosyanın adını bloğun başlığına koyar. `{2-3}` satırları işaretler: `{1,4-6}` gibi, 1'den sayılan satırlar ve aralıklar.

```oku-example
{"code":{"k":"code","src":"```python title=\"src/rooms.py\" {2-3}\ndef book(room, night):\n    with lock(room.no, night):\n        if room.taken(night):\n            raise Taken(room.no)\n        return Booking(room.no, night)\n```","lang":"markdown"},"output":"```python title=\"src/rooms.py\" {2-3}\ndef book(room, night):\n    with lock(room.no, night):\n        if room.taken(night):\n            raise Taken(room.no)\n        return Booking(room.no, night)\n```"}
```

Bir değişiklikte dili `diff` çitine yazın: `lang=python`. İki taraf da kendi renklerini korur, silinen ve eklenen satırların zemini ayrıdır, başlık bunları sayar. İşaretler kendi sütununda durur, metnin parçası değildir. Satır numaraları dosyanındır: silinen satırda eskisi, ötekilerde yenisi; bir `@@` satırı varsa onun söylediği yerden başlar. Kopyalama düğmesi kodun değişiklikten sonraki hâlini verir. İki anahtarı da taşımayan yalın `diff` çiti yama olarak kalır, kopyalama düğmesi de yamayı verir.

```oku-example
{"code":{"k":"code","src":"```diff lang=python title=\"src/rooms.py\"\n def book(room, night):\n-    if room.taken(night):\n-        raise Taken(room.no)\n-    return Booking(room.no, night)\n+    with lock(room.no, night):\n+        if room.taken(night):\n+            raise Taken(room.no)\n+        return Booking(room.no, night)\n```","lang":"markdown"},"output":"```diff lang=python title=\"src/rooms.py\"\n def book(room, night):\n-    if room.taken(night):\n-        raise Taken(room.no)\n-    return Booking(room.no, night)\n+    with lock(room.no, night):\n+        if room.taken(night):\n+            raise Taken(room.no)\n+        return Booking(room.no, night)\n```"}
```

`oku check` blokta olmayan bir satırın işaretlendiğini, dili yazılıp hiçbir satırı değişmeyen bir `diff`i ve bir harfi yanlış yazılmış anahtarı bildirir (`code-info`). Tek bir satır hakkındaki not için [annotated-code](#annotated-code) ve `"notes":"under"` kullanın.

### annotated-code {#annotated-code}

Numaralı kod açıklamaları. Kaynağın içindeki `(1)` / `(2)` gibi imler, yanlarında numaralı bir yan panelle eşleşen dairesel vurgu rozetlerine dönüşür. Bir rozetin üzerine gelmek, ipucunu satırın ALTINA açar (kodu hiç örtmez) ve gösterdiği satırı vurgular. Rozetle panel öğesi arasında gidip gelmek için tıklayın. İçinde imden başka bir şey olmayan yorum, `# (1)` ya da `// (1)`, hem sayfada hem kopyalama düğmesinin verdiği metinde imle birlikte kalkar.

Her açıklama ayrıca bir aralık ya da küme işaretlemek için `lines` (1'den başlayan satır belirtimi — `"3"`, `"1-3"`, `"1,5-7"`) ve/veya üzerine gelindiğinde belirli metin parçalarını vurgulamak için `match` (dizge ya da dizi) taşıyabilir. `lines` verilmiş ve satır içinde `(N)` imi yoksa rozet kendiliğinden listelenen ilk satırın başına yerleşir — kaynak temiz kalır.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"annotated-code\",\n  \"language\": \"javascript\",\n  \"source\": \"const x = 1; // (1)\\nfunction greet(name) {\\n  return `Hello, ${name}!`;\\n}\",\n  \"annotations\": [\n    { \"id\": 1, \"content\": \"<code>const</code> blok kapsamlı bir bağ oluşturur.\" },\n    { \"id\": 2, \"content\": \"İşlev gövdesi — 2-4. satırları vurgular.\", \"lines\": \"2-4\" },\n    { \"id\": 3, \"content\": \"Şablon dizgesinde değer yerleştirme.\", \"match\": \"${name}\" }\n  ]\n}","lang":"json"},"output":{"k":"annotated-code","src":"const x = 1; // (1)\nfunction greet(name) {\n  return `Hello, ${name}!`;\n}","lang":"javascript","annotations":[{"id":1,"content":"<code>const</code> blok kapsamlı bir bağ oluşturur."},{"id":2,"content":"İşlev gövdesi — bu rozetin üzerine gelmek 2-4. satırları kenar sütununda vurgular.","lines":"2-4"},{"id":3,"content":"Şablon dizgesinde değer yerleştirme — bu rozetin üzerine gelmek <code>${name}</code> parçasını vurgular.","match":"${name}"}]}}
```

`"notes":"under"` açıklamaları gözden geçirenin notlarına çevirir: her biri ilgili son satırın altında açıkça durur, rozet ve liste yoktur. Notun bir başlığı (`title`) ve başlığın yanındaki noktanın rengini veren bir tonu (`tone`: `note`, `warning`, `danger`, `success`) olabilir. Bloktaki `title`, `marks` ve `"diff":true`, [kod çitindekilerin](#code) aynısıdır. `lines`, diff'te de `src` içindeki satırları yazıldığı sırayla 1'den sayar. Kopyalama düğmesi notları dışarıda bırakır.

```oku-example
{"code":{"k":"code","src":"{\n  \"lang\": \"sql\",\n  \"title\": \"src/rooms.sql\",\n  \"diff\": true,\n  \"notes\": \"under\",\n  \"src\": \" SELECT room, night\\n-FROM bookings\\n+FROM bookings FOR UPDATE\\n WHERE room = 12\",\n  \"annotations\": [\n    {\n      \"id\": 1,\n      \"lines\": \"3\",\n      \"title\": \"Önemli\",\n      \"tone\": \"warning\",\n      \"content\": \"Satırlar okunmadan önce kilitleniyor; iki kişi aynı odayı aynı gece için ayıramaz.\"\n    }\n  ]\n}","lang":"json"},"output":{"k":"annotated-code","lang":"sql","title":"src/rooms.sql","diff":true,"notes":"under","src":" SELECT room, night\n-FROM bookings\n+FROM bookings FOR UPDATE\n WHERE room = 12","annotations":[{"id":1,"lines":"3","title":"Önemli","tone":"warning","content":"Satırlar okunmadan önce kilitleniyor; iki kişi aynı odayı aynı gece için ayıramaz."}]}}
```

### Yan yana resimler, önce ve sonra {#images}

Art arda satırlara yazılan resimler yan yana durur; her birinin altında kendi sözü yazar: varsa resmin başlığı, `![alt](a.png "Söz")`, yoksa alt metni. Üç resim bir satırı paylaşır, dört resim ikişer ikişer dizilir, telefonda bir satırda ikiden çok resim olmaz. Grubun altındaki italik satır bütün grubun açıklamasıdır; ardından gelen `{#id}` onu numaralı bir şekil yapar. İki resim arasında boş satır varsa resimler eskisi gibi alt alta kalır.

```oku-example
{"code":{"k":"code","src":"![Otopark olarak kullanılan meydan](img/square-before.svg)\n![Ağaçları ve havuzuyla meydan](img/square-after.svg)","lang":"markdown"},"output":"![Otopark olarak kullanılan meydan](img/square-before.svg)\n![Ağaçları ve havuzuyla meydan](img/square-after.svg)"}
```

Aynı yerin iki resmi, "ne değişti?" sorusunu üst üste durunca daha çabuk yanıtlar. Alt metinleri `Önce |` ve `Sonra |` ile başlatın; okur aradaki çizgiyi sürükler ya da ok tuşlarıyla oynatır. `Before |` / `After |` ile `Eski |` / `Yeni |` de olur. Başka bir etiket iki resimde de çift çizgi ister, `2019 || Meydan`; böylece sıradan bir alt metindeki tek `|` hiçbir şey açmaz. Kâğıtta sürüklenecek bir şey yoktur: basılan sayfada ikisi yan yana durur.

```oku-example
{"code":{"k":"code","src":"![Önce | Meydan otoparktı](img/square-before.svg)\n![Sonra | Ağaçlar ve havuz geldi](img/square-after.svg)","lang":"markdown"},"output":"![Önce | Meydan otoparktı](img/square-before.svg)\n![Sonra | Ağaçlar ve havuz geldi](img/square-after.svg)"}
```

GitHub aynı iki satırı iki resim olarak çizer. `oku check`, aralarında boş satır olduğu ya da etiketi eksik kaldığı için çift olarak açılmayacak etiketli resimleri (`image-pair`) ve biçimleri farklı olduğu için çizginin altında hiçbir şeyin üst üste gelmediği bir çifti (`image-pair-shape`) bildirir.

### math {#math}

KaTeX'in çizdiği bir formül. ```` ```math ```` çiti, kendi satırında ortalanmış bir gösterim formülüdür. Cümle içinde `$…$` satır içi, `$$…$$` gösterim formülüdür. GitHub da iki biçimi çizer; kaynak taşınabilir kalır.

`$` çoğu zaman paradır, bu yüzden bir formülün formüle benzemesi gerekir. Açılış `$` işaretinden sonra boşluk olmayan bir karakter gelir, kapanış `$` boşluk olmayan bir karakterden sonra gelir ve kapanıştan hemen sonra rakam gelmez. Noktalama işaretinden önceki `$` ve `${` hiçbir zaman formül açmaz. `\$` düz bir dolar işaretidir; kod parçası içindeki `$` koddur. Böylece `$5 and $10`, `$10-$20` ve `${HOME}` metin olarak kalır.

KaTeX yalnızca formül içeren sayfada, kitin kendi kopyasından yüklenir (sabitlenmiş tek sürüm, yazı tipleri dahil; formüller ağ olmadan da çizilir). Formüller metin rengini kullanır, böylece temayı izler. `oku check`, KaTeX'in reddedeceği formülü satırıyla bildirir: dengesiz ayraçlar ya da ortamlar `math-invalid`, KaTeX'in tanımadığı komut `math-unknown-command` olur. Tarayıcıda yine de çizilemeyen formül yerinde kaynağını gösterir ve uyarı göstergesine bir uyarı düşer.

```oku-example
{"code":{"k":"code","src":"```math\n\\int_0^1 x^2\\,dx = \\frac{1}{3}\n```\n\nEnerji $E = mc^2$'dir ve $a_n = \\sum_{k=1}^{n} \\frac{1}{k^2}$ yakınsar. Fiyatı $5 ile $10 arası — para metin olarak kalır.","lang":"markdown"},"output":"```math\n\\int_0^1 x^2\\,dx = \\frac{1}{3}\n```\n\nEnerji $E = mc^2$'dir ve $a_n = \\sum_{k=1}^{n} \\frac{1}{k^2}$ yakınsar. Fiyatı $5 ile $10 arası — para metin olarak kalır."}
```

Kimliği olan bir ayrık formül numaralanır. Kimliği çitin bilgi dizgesine yazın, ```` ```math {#eq-energy} ````; formül, sütunun sağ kenarında belge sırasıyla kendi sayacından "(N)" alır. Kimliği olmayan formül numara almaz, sayaçta da yer tutmaz; kimsenin anmadığı bir numara yalnızca gürültüdür. Sayfanın başka bir yerindeki `[](#eq-energy)`, bir şekle yapılan başvurunun "Şekil 1" demesi gibi "(1)" der ve formülden önce de gelebilir. Numara her dilde aynı biçimdedir, çevrilecek bir sözcük yoktur. Kimlik, başlık ve şekil kimlikleriyle aynı ad alanını paylaşır; sayfada olmayan bir kimliğe başvuru `oku check` içinde `xref-dangling` olur. JSON yükünde blok `"id"` alır.

```oku-example
{"code":{"k":"code","src":"Kütle ve enerji tek bir niceliktir, [](#eq-ref-energy) bunu söyler.\n\n```math {#eq-ref-energy}\nE = mc^2\n```","lang":"markdown"},"output":"Kütle ve enerji tek bir niceliktir, [](#eq-ref-energy) bunu söyler.\n\n```math {#eq-ref-energy}\nE = mc^2\n```"}
```

## Vurgu yapı taşları {#emphasis}

callout, insight, info-tip — içeriği farklı ağırlıklarla öne çıkarmanın üç yolu. Ağırlığı, okuyucuya vermek istediğiniz işarete göre seçin.

### callout {#callout}

Blok düzeyinde temalı not. `type` renk bandını seçer: `warn` / `warning` / `caution` (kehribar), `danger` (kırmızı), `success` / `tip` (yeşil), `info` / `note` (vurgu mavisi), `neutral` (gri, varsayılan). `title` isteğe bağlıdır. `content` bir richString'dir. İsteğe bağlı `bind`, bu callout'u aynı bind anahtarını taşıyan başka bir blokla eşler — birinin üzerine gelmek ötekini parlatır (bkz. Kesişen özellikler › Birlikte vurgulanan çiftler).

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"warn\",\n  \"title\": \"Kilide dikkat\",\n  \"content\": \"Sıkıştırma bir üstveri kilidi tutar; uzun işler yazarları bekletir.\"\n}","lang":"json"},"output":"> [!WARN] warn\n> Sarı çerçeveli; çekinceler için kullanılır."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"danger\",\n  \"title\": \"danger\",\n  \"content\": \"Kırmızı çerçeveli; kırıcı değişiklikler ya da riskler için kullanılır.\"\n}","lang":"json"},"output":"> [!DANGER] danger\n> Kırmızı çerçeveli; kırıcı değişiklikler ya da riskler için kullanılır."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"success\",\n  \"title\": \"success\",\n  \"content\": \"Yeşil çerçeveli; onaylar için kullanılır.\"\n}","lang":"json"},"output":"> [!SUCCESS] success\n> Yeşil çerçeveli; onaylar için kullanılır."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"neutral\",\n  \"title\": \"neutral\",\n  \"content\": \"Gri çerçeveli; genel notlar için kullanılır.\"\n}","lang":"json"},"output":"> [!NEUTRAL] neutral\n> Gri çerçeveli; genel notlar için kullanılır."}
```

### insight {#insight}

Ana çıkarım için bir alıntı kutusu. Gri bir kart üstünde kalın bir cümledir ve her bölümde aynı görünür, bu yüzden uyarı sanılmaz — bölüm başına yavaşlamaya değen tek cümleyi işaretlemek için kullanılır.

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"insight\", \"content\": \"Kilitleme yapı taşı katalogdur. Anlık görüntüler ise çok sürümlü çalışmanın düzeneğidir.\" }","lang":"json"},"output":{"k":"insight","b":"Kilitleme yapı taşı katalogdur. Anlık görüntüler ise çok sürümlü çalışmanın düzeneğidir."}}
```

### info-tip {#info-tip}

Kılık değiştirmiş yerel `<details>` — varsayılan olarak kapalıdır, tıklayınca açılır. Göz gezdirme yolunu bozmadan isteğe bağlı derinliği ertelemek için kullanın. `content` bir içerik bloğu dizisi alır (paragraf, kod, callout, ...).

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"info-tip\",\n  \"summary\": \"Kilit gerçekte nasıl çalışır\",\n  \"content\": [\n    { \"kind\": \"paragraph\", \"content\": \"İki yazar yarışır ...\" }\n  ]\n}","lang":"json"},"output":"> [!TIP] Canlı bir info-tip açmak için tıklayın\n> Okuyucuların meraklı %5'i hikâyenin tamamını isterken kalan %95'inin ilerlemesi gerektiğinde doğru yapı taşı info-tip'tir."}
```

## Yapılandırılmış yerleşim yapı taşları {#layout}

tldr, kpi-grid, compare-grid, step-flow — düzyazının doğru biçim olmadığı yerler için.

### tldr {#tldr}

Yalnızca üst düzeyde kullanılır. İsteğe bağlı `title`, bir `summary` satırı ve `bullets` taşıyan öne çıkarılmış açılış kutusu — her madde zengin metindir.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"tldr\",\n  \"summary\": \"Tek cümlelik öz.\",\n  \"bullets\": [\n    \"Üç ila beş somut madde.\",\n    \"Her madde sözlük terimi gibi satır içi türler taşıyabilir.\"\n  ]\n}","lang":"json"},"output":"> [!TLDR] TL;DR (örnek)\n> Tek cümlelik öz. Özet satırı maddelerden büyüktür ve önce okunur.\n>\n> - Üç ila beş somut madde.\n> - Her madde sözlük terimi ya da bağlantı gibi satır içi türler taşıyabilir.\n> - Asıl kullanımı üst düzeyde durmasıdır; buradaki metnin içinde örnek olsun diye duruyor."}
```

### kpi-grid {#kpi-grid}

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"kpi-grid\",\n  \"tiles\": [\n    { \"num\": \"17\",   \"label\": \"Yapı taşı\" },\n    { \"num\": \"JSON\", \"label\": \"Kaynak\" },\n    { \"num\": \"0\",    \"label\": \"İçerik için derleme adımı\" }\n  ]\n}","lang":"json"},"output":{"k":"kpi-grid","tiles":[{"num":"17","label":"Yapı taşı"},{"num":"JSON","label":"Kaynak"},{"num":"0","label":"İçerik için derleme adımı"}]}}
```

### compare-grid {#compare-grid}

Yan yana kartlar. `verdict` değeri `good`, `bad` ya da `neutral` olur — üst kenarlığın rengini belirler. Üç kart tek satırı paylaşır; daha fazlası ikişer ikişer dizilir ve tek kalan sonuncu, satırını doldurur. Telefonda alt alta gelirler.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"compare-grid\",\n  \"cards\": [\n    { \"verdict\": \"bad\",  \"title\": \"Önce\", \"content\": \"...\" },\n    { \"verdict\": \"good\", \"title\": \"Sonra\", \"content\": \"...\" }\n  ]\n}","lang":"json"},"output":{"k":"compare-grid","cards":[{"t":"Elle yazılan HTML (v1)","b":"Elle yazılmış etiketler. Ağaç düzenlemeleri dizge işlemleriyle. Yapay zekâ araçları için kırılgan.","verdict":"bad"},{"t":"Yazılan JSON","b":"Yapılandırılmış ağaç. Atomik düzenlemeler. Sözleşme JSON.parse'tır.","verdict":"good"}]}}
```

Kapsam çeşitlemesi — `verdict` değerini `in` (yeşil kenarlık) ya da `out` (soluk) yapın ve kartın içine madde listesi koymak için `items` kullanın. `content` ile `items` bir arada bulunabilir — önce content, altında items işlenir.

Izgaraya `"preview": true` verildiğinde ızgara bir **seçiciye** dönüşür: `href` değeri sayfa içi bir çapa olan her kart, o çapadan sonra gelen figürün siluetini gösterir. Resim, kartın yanına ayrıca yazılmaz; işlenmiş figürden klonlanır, böylece okuyucunun varacağı şeyle çelişmesi olanaksızdır. Yazılar düşürülür — sütunun tamamı için dizilmiş bir figür, sütunun aşağı yukarı dörtte birinde gösterilir ve orada bir etiket yazı değil kirdir — adı zaten kartın kendi başlığı taşır. Düzyazıya ya da hiçbir şeye bağlanan kart olduğu gibi kalır, yani bayrağı karışık bir ızgarada açmak güvenlidir. [`docs/charts.md`](charts.tr.md) bunu 53 grafik türünün tamamı için kullanır.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"compare-grid\",\n  \"cards\": [\n    { \"verdict\": \"in\",  \"title\": \"v1\",      \"items\": [\"...\"] },\n    { \"verdict\": \"out\", \"title\": \"İleride\", \"items\": [\"...\"] }\n  ]\n}","lang":"json"},"output":{"k":"compare-grid","cards":[{"t":"Şimdi çıkıyor","b":"- JSON kaynağından çalışma zamanında işleme\n- EN/TR destekli çok alanlı sözlük\n- Visual Viewport parmakla yakınlaştırma düzeltmesi\n- Derlenmiş sitelerde Pagefind araması","verdict":"in"},{"t":"Kapsam dışı","b":"- Markdown ile yazma yolu\n- Sunucu tarafında işleme\n- Kullanıcı başına kimlik doğrulama\n- Satır içi sözlük düzenleme arayüzü","verdict":"out"}]}}
```

### step-flow {#step-flow}

Sıralı eylemler, derleme adımları ya da geçiş yolları için numaralı kartlar.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"step-flow\",\n  \"steps\": [\n    { \"num\": \"1\", \"title\": \"Kurulum\", \"meta\": \"~1 dk\", \"content\": \"oku init\" },\n    { \"num\": \"2\", \"title\": \"Yazım\", \"content\": \"JSON sayfasını yazın.\" }\n  ]\n}","lang":"json"},"output":{"k":"step-flow","steps":[{"t":"Kurulum","b":"docs kökünüze cd ile girin; ardından oku init orada _oku sembolik bağını ve bir index.html iskeletini kurar.","meta":"~1 dk · proje başına bir kez"},{"t":"Yazım","b":"Yan yana bir JSON sayfası ve bir HTML iskeleti yazın; işleyici JSON'u sayfa yüklenirken çeker.","meta":"yinelemeli"},{"t":"Derleme","b":"oku build → dist/standalone/ (tek dosyalık HTML'ler) ve dist/site/ (ortak varlıklı çok sayfalı site + manifest + llms.txt + Pagefind).","meta":"yayına almadan ya da tek dosyayı paylaşmadan önce"}]}}
```

### timeline {#timeline}

Her girdisi bir **durum** taşıyan sıralı bir dizi. Hem sıranın hem
durumun anlatının parçası olduğu yerde kullanın: bir iddianın sonradan
düzeltildiği hata ayıklama öyküsü, karar günlüğü, olay sırası, sürüm
geçmişi.

Komşusu [step-flow](#step-flow) ve yanlış olanı seçmek sık yapılan
hatadır. step-flow, **okuyucunun izlemesi beklenen bir yordamdır**;
orada her adım eşit ölçüde doğrudur. Timeline ise **olanların
kaydıdır** ve üzerindeki bir girdi sonradan bırakılmış bir iddia
olabilir — nokta bu yüzden bir durum taşır, adım numarası taşımaz.

`status` şunlardan biridir: `note` (varsayılan, sessiz içi boş nokta),
`done` (dolu, sonuçlanmış), `open` (içi boş, ileri sürülmüş ama
sonuçlanmamış) ya da `dropped` (içi boş, geri alınmış ya da yerini
başkasına bırakmış). `label` girdiye yazarın kendi verdiği addır —
rengi durum, anlamı etiket taşır; böylece `"iddia #1"`, `"2026-03-04"`
ve `"v0.4.0"` her biri için ayrı renk uydurmadan çalışır.

```oku-example
{"code":{"k":"code","lang":"json","src":"{\n  \"k\": \"timeline\",\n  \"events\": [\n    {\n      \"status\": \"open\",\n      \"label\": \"iddia #1\",\n      \"t\": \"\\\"Sorun motorun derlemesinde\\\"\",\n      \"b\": \"Kodun ilk okuması. Akla yatkın ve **doğrulanmamış** — bir kuşku, bulgu değil.\"\n    },\n    {\n      \"status\": \"dropped\",\n      \"label\": \"düzeltildi\",\n      \"t\": \"Öteki yöne fazla yüklenildi\",\n      \"b\": \"Sonra \\\"tamamen bizim boşluğumuz\\\" tarafına savruldu. O da erkendi; yol henüz ölçülmemişti.\"\n    },\n    {\n      \"status\": \"done\",\n      \"label\": \"doğrulandı\",\n      \"t\": \"Boşluk gerçek ve bize ait\",\n      \"b\": \"Oluşturma yolu ölçüldü. `e326b65` ile düzeltildi.\"\n    }\n  ]\n}"},"output":{"k":"timeline","events":[{"status":"open","label":"iddia #1","t":"\"Sorun motorun derlemesinde\"","b":"Kodu okurken gelen ilk sezgi: içeri alınmış derleme değeri başka biçimde veriyor olmalı. Akla yatkın ve **doğrulanmamış** — bir kuşku, bulgu değil."},{"status":"dropped","label":"düzeltildi","t":"Öteki yöne fazla yüklenildi","b":"Sonra \"tamamen bizim boşluğumuz, motorun suçu yok\" tarafına savruldu. O da erkendi: uzak yol henüz ölçülmemişti."},{"status":"done","label":"doğrulandı","t":"Boşluk gerçek ve bize ait","b":"Oluşturma yolu ölçüldü. Dönüştürücümüz üstveri *verildiğinde* çalışıyor, ama birincil API hiç geçersiz kılınmamıştı — değer, dönüştürücü çalışmadan önce yok oluyordu. `e326b65` ile düzeltildi."},{"status":"note","label":"hâlâ açık","t":"Bir boşluk aşağı akışta duruyor ve bize ait değil","b":"Bellekteki şema alanı taşıdığı hâlde diske yazılan dosya onu atlıyor. Bu kayıp, doğru şema teslim edildikten sonra, satıcının yazma yolunun içinde oluşuyor."}]}}
```

### copy {#copy}

Okuyucunun alıp götürmesi için duran bir bölüm ve — mesele bir alıntı
değil bir düzeltme ise — onun yerine geçeceği metin. Bir gözden
geçirenin sık yazdığı tek cümle için var: *şunu şununla değiştirin*.

Tek kaynak, üç biçim. **Markdown** kaynağın kendisidir; panodan geçen
metin hiç değişmez. **Düz**, aynı metnin sözdizimi ayıklanmış hâlidir;
biçimlendirme kabul etmeyen alanlar için. **Zengin**, bu sayfanın
sınıflarını, kimliklerini ve satır içi biçemlerini taşımayan anlamsal
HTML'dir — hedef kendi biçemini uygular; bunları da taşıyan bir kopya
yapıştırılmış gibi durur ve hiçbir temayı izlemez.

`before` verirseniz iki yarı sözcük sözcük karşılaştırılır; okuyucu iki
paragrafı kendi karşılaştırmak yerine doğrudan değişikliği görür. İki
yarı bir düzeltme değil baştan yazım ise `"diff": false` bunu kapatır.
`formats` düğmeleri daraltır. `before` yarısı her zaman yalnızca düz
metin sunar: işi hedef belgede *bulunmaktır* ve hiçbir arama kutusu
zengin metin almaz.

```oku-example
{"code": {"k": "code", "lang": "json", "src": "{\n  \"k\": \"copy\",\n  \"t\": \"Uyumluluk tablosu, üçüncü satır\",\n  \"before\": \"Iceberg 1.10.0 etkilenmiyor.\",\n  \"b\": \"Iceberg 1.10.0 etkileniyor; düzeltme Apache main dalına girdi.\"\n}"}, "output": {"k": "copy", "t": "Uyumluluk tablosu, üçüncü satır", "before": "Iceberg 1.10.0 etkilenmiyor.", "b": "Iceberg 1.10.0 etkileniyor; düzeltme Apache main dalına girdi."}}
```

## live-snippet {#visual}

Düzenlenebilir HTML/CSS/JS metin alanı + korumalı iframe önizlemesi.

### live-snippet {#live-snippet}

Korumalı iframe önizlemesiyle düzenlenebilir HTML/CSS/JS. Girişte 220 ms geciktirme. `language` şimdilik yalnızca `html-css-js` değerini alır (v1'in tek kipi). Sıfırla düğmesi özgün `source` içeriğini geri getirir.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"live-snippet\",\n  \"label\": \"Renk geçişini ve iletiyi düzenleyin\",\n  \"source\": \"<style>...</style>\\n<div>...</div>\"\n}","lang":"json"},"output":{"k":"live-snippet","src":"<style>\n  body { margin:0; height:100vh; display:grid; place-items:center;\n         background: linear-gradient(135deg, #115e59, #2dd4bf);\n         font-family: system-ui; }\n  .box { background:white; padding:20px 28px; border-radius:12px;\n         box-shadow:0 8px 24px rgba(0,0,0,0.15); }\n  h1 { margin:0 0 6px; color:#0f766e; font-size:20px; }\n  p  { margin:0; color:#475569; font-size:14px; }\n</style>\n<div class=\"box\">\n  <h1>Parçacığı deneyin</h1>\n  <p>Soldaki kaynağı düzenleyin.</p>\n</div>","label":"İşaretlemeyi düzenleyin — önizleme anında güncellenir"}}
```

## Satır içi türler {#inline}

Her richString içinde kullanılır — paragraph.content, list.items[*], callout.content ve benzerleri. Bir dizide dizgeleri bu nesnelerle karıştırın.

### glossary-term {#glossary-term}

Üzerine gelince tanımı taşıyan bir ipucu açılır; tıklayınca sabitlenir. `term` değerini etkin sözlük alanlarında öncelik sırasıyla çözer. İki alan aynı terimi kullandığında ayrımı `in` yapar. `lang`, o örnek için proje dilini geçersiz kılar.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"paragraph\",\n  \"content\": [\n    \"Üzerine gelin: \",\n    { \"kind\": \"glossary-term\", \"term\": \"ACID\", \"text\": \"ACID\" },\n    \" — sabitlemek için tıklayın; açık kalması için imleci ipucuna doğru götürün.\"\n  ]\n}","lang":"json"},"output":"Üzerine gelin: [ACID](#g/ACID) — sabitlemek için tıklayın; açık kalması için imleci ipucuna doğru götürün."}
```

### ext-ref {#ext-ref}

glossary-term gibidir ama dış varlıklar içindir (araçlar, makaleler, kişiler). Üzerine gelme, köprü kurma ve sabitleme davranışı aynıdır. `_oku/extrefs/<domain>.json` dosyasından okur (ya da proje kit.json değişikliklerinden). Her girdinin bir `summary` ve bir `link` alanı vardır; ipucu adı ve özeti gösterir, yanında bağlantıya giden bir Daha fazlası düğmesi bulunur.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"paragraph\",\n  \"content\": [\n    \"Gücünü şuradan alır: \",\n    { \"kind\": \"ext-ref\", \"name\": \"Pagefind\", \"text\": \"Pagefind\" },\n    \" — kart için üzerine gelin, sabitlemek için tıklayın, yeni sekmede açmak için satır içi bağlantıya tıklayın.\"\n  ]\n}","lang":"json"},"output":"Gücünü şuradan alır: [Pagefind](#x/Pagefind) — kart için üzerine gelin, sabitlemek için tıklayın, yeni sekmede açmak için satır içi bağlantıya tıklayın."}
```

### filepath {#filepath}

`[etiket](#f/<yol>)` — okurun içine bakabildiği bir yol. Üzerine gelince önizleme, tıklayınca dosyanın tamamı; kopyalama düğmesi de yolun kendisini verir. Bir yolu kod aralığı içine yazacağınız her yerde buna uzanın; `oku check`, gerçek bir dosyayı adlandıran böyle bir aralık bulduğunda `path-in-code-span` der. Görünen kısım etikettir, yani yazar yolu iki kez yazar ve ikincisi GitHub'ın bağladığı yerdir.

Yol önce sayfanın kendi dizinine, sonra proje köküne göre çözülür — metin, yolları kökten yazar ([`src/oku/cli.py`](#f/src/oku/cli.py)), okur da onları bir düzenleyiciye böyle yazar; sayfanın yanındaki bir dosya ise kökte aynı adlı bir dosya belirse bile anlamını korur. Mutlak yol yazıldığı gibi alınır.

Yol, bir derleyicinin yazdığı gibi bir satırla ya da aralıkla bitebilir: [`starter.md:3`](#f/../src/oku/templates/starter.md:3), [`starter.md:1-6`](#f/../src/oku/templates/starter.md:1-6). Kart o zaman dosyanın başını değil, o satırın çevresindeki satırları önizler; görüntüleyici dosyayı o satırlar işaretlenmiş olarak açar — satır numarası kaynağın satırı olduğu için markdown dosyası Kaynak görünümünde — ve düzenleyici bağlantısı da orada açar. Önce dizenin tamamı yol olarak denenir; böylece adı gerçekten `:2` ile biten bir dosyaya hâlâ ulaşılır. Aynı dosyanın birkaç satırını anan bir sayfa o dosyayı bir kez taşır. Satır dosyanın sonunu aşıyorsa `oku check` `filepath-line` der.

Her tür dosya, bir metin bağlantısının açtığı aynı [görüntüleyicide](#markdown-viewer) açılır: pencereyi doldurur, dosyanın tam yolunu ve geri dönüş yolunu taşır. `.md` işlenmiş olarak, metin olarak okunabilen her şey uzantısından anlaşılan dille renklendirilmiş kod olarak, görsel, video ve ses dosyaları kendileri olarak gösterilir. Sayfanın kendisinden açılan bir durağan görsel ise okurun yakından bakmak istediği yer olduğu için kaydırılıp yakınlaştırılabilen ışık kutusunda açılır.

Yolu bir kod aralığına yazacağınız her yerde buna uzanın; tablo hücreleri de buna dâhil — dosyalardan oluşan bir tablo, okurun gidip bulması gereken şeylerin listesidir ve rozet tam da bu çıkmazı kapatmak için vardır. Gerçekten var olan bir dosyayı adlandıran bir aralık gördüğünde `oku check` uyarı düzeyinde `path-in-code-span` der, `oku check --fix` ise hepsini yeniden yazar: metinde, GFM hücrelerinde ve `oku-*` yüklerinde; ön bilgiye, düz çitlere ve var olan bağlantılara dokunmadan. Yalnızca ayırıcı taşıyan aralıklar değerlendirilir, bu yüzden düz bir `kit.json` — bir cümlenin okura oluşturmasını söylediği dosya — hiçbir zaman bu projenin kendi dosyasıyla karıştırılmaz. Yayımlamayacağınız bir dosya da rozete dönüştürülmez: rozet, dosyanın içeriğini sayfaya taşır; bu yüzden adı gizli bilgi dosyası gibi duran (`.env`, `*.pem`, `id_rsa`) ya da git'in yok saydığı bir dosya kod aralığı olarak kalır. Böyle bir dosyayı sayfaya koymak için bağlantıyı elle yazın.

Baytlar sayfanın İÇİNDE taşınır — sayfanın adlandırdığı dosyalar, ONLARIN adlandırdıkları (böylece görüntülenen bir dosyanın içindeki rozet de açılır) ve görüntülenen bir markdown dosyasının gösterdiği görseller, her biri o dosyanın kendi dizininden bulunarak; önizlemenin üç dağıtım biçiminde de çalışmasının nedeni budur — hiçbir biçim dosyayı okuma anında getiremez, çünkü asıl işe yarayan göndermeler sunulan ağacın dışını gösterir ve tek dosyalık sayfanın getirme yapacağı bir kaynak yoktur. Sınır da buradan gelir: boyut sınırını aşan ya da proje kökünün dışına düşen bir dosya için rozet yalnızca adı gösterir, yolu kopyalar ve üzerine gelindiğinde neden fazlası olmadığını söyler. `oku check` her ikisini de bildirir; böylece açılmayacak bir önizleme, okurun tıklayarak keşfettiği bir şey değil, derleme anında verilen bir uyarı olur. Görüntülenen bir dosyanın gösterdiği görseller tanesi en çok 2 MB, hepsi en çok 4 MB olmak üzere, sayfaya en yakın dosyalardan başlanarak taşınır; bunu aşan bir görsel, sayfanın açıldığı yerde aranır.

```oku-example
{"code":{"k":"code","src":"The project's own settings live in [`kit.json`](#f/kit.json), and a new\npage starts from [`starter.md`](#f/../src/oku/templates/starter.md).\n","lang":"markdown"},"output":"The project's own settings live in [`kit.json`](#f/kit.json), and a new page starts from [`starter.md`](#f/../src/oku/templates/starter.md)."}
```

### code, em, strong, link {#code-em-strong-link}

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"paragraph\",\n  \"content\": [\n    \"Satır içi \",\n    { \"kind\": \"code\",   \"text\": \"build_manifest()\" },\n    \", \",\n    { \"kind\": \"em\",     \"text\": \"eğik\" },\n    \", \",\n    { \"kind\": \"strong\", \"text\": \"kalın\" },\n    \" ve yeni sekmede açılan bir \",\n    { \"kind\": \"link\",   \"text\": \"jsDelivr\", \"href\": \"https://cdn.jsdelivr.net\" },\n    \" bağlantısı.\"\n  ]\n}","lang":"json"},"output":"Satır içi `build_manifest()`, *eğik*, **kalın** ve yeni sekmede açılan bir [jsDelivr](https://cdn.jsdelivr.net) bağlantısı."}
```

Dipnotlar ve kaynak biçimli bağlantılar sayfanın tamamında çözülür; tanım, kullanıldığı yerden uzakta durabilir — kaynağın sonunda ya da bambaşka bir blokta. Aşağıdaki paragraf canlıdır: bir dipnot[^ref-demo] ve bu sayfanın altındaki tanımlardan işlenen bir [kaynak bağlantısı][pagefind-site].

```markdown
A claim that needs a source[^ref-demo] and a [reference link][pagefind-site].

[^ref-demo]: Definitions may appear anywhere on the page.
[pagefind-site]: https://pagefind.app "Pagefind"
```

Satır içi yapılar iki yönde de iç içe geçer — vurgunun içinde bağlantı, bağlantının içinde vurgu, kalının içinde kod aralığı. Yalnızca kod aralığı gövdesini olduğu gibi tutar; ters tırnak içine yazılan markdown kaynak olarak görünür kalır.

```oku-example
{"code":{"k":"code","src":"İç içe geçme işler: **[kalın bir bağlantı](https://example.com)**, [**kalın** içeren bağlantı](https://example.com), **kalının içinde `kod`** ve **içinde *eğik* olan kalın**. Ters tırnağın içinde hiçbir şey ayrıştırılmaz: `**[a](b)**`.","lang":"markdown"},"output":"İç içe geçme işler: **[kalın bir bağlantı](https://example.com)**, [**kalın** içeren bağlantı](https://example.com), **kalının içinde `kod`** ve **içinde *eğik* olan kalın**. Ters tırnağın içinde hiçbir şey ayrıştırılmaz: `**[a](b)**`."}
```

Bağlantı metni, dengeli olduğu sürece köşeli parantez içerebilir; çıplak bir adres de bağlantıdır (GitHub'ın genişletilmiş otomatik bağlantısı). Cümleyi bitiren noktalama bağlantıya katılmaz, kapanan parantez yalnızca adres bir parantez açtıysa katılır, alan adında da en az bir nokta olmalıdır; bu yüzden `http://localhost` düz metin kalır. E-posta adresi de, çıplak ya da açılı ayraç içinde, aynı biçimde `mailto:` bağlantısı olur; `kisi@localhost` düz metin kalır.

```oku-example
{"code": {"k": "code", "src": "Bkz. [2025 çalışması **[özet]**](https://example.com/study) ya da https://example.com/notes. Bir viki yolu parantezini korur: https://en.wikipedia.org/wiki/Mercury_(planet).", "lang": "markdown"}, "output": "Bkz. [2025 çalışması **[özet]**](https://example.com/study) ya da https://example.com/notes. Bir viki yolu parantezini korur: https://en.wikipedia.org/wiki/Mercury_(planet)."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"paragraph\",\n  \"content\": [\n    \"Temizlenmiş satır içi HTML olduğu gibi geçer: \",\n    { \"kind\": \"html\", \"text\": \"<kbd>Ctrl</kbd>\" },\n    \" + \",\n    { \"kind\": \"html\", \"text\": \"<kbd>C</kbd>\" },\n    \" seçimi kopyalar; kimya dipnotu olarak da H<sub>2</sub>O.\"\n  ]\n}","lang":"json"},"output":"Temizlenmiş satır içi HTML olduğu gibi geçer: <kbd>Ctrl</kbd> + <kbd>C</kbd> seçimi kopyalar; kimya dipnotu olarak da H<sub>2</sub>O."}
```

## Sayfa başına üstveri {#metadata}

Yazmanız gereken iki alan var: `title` ve `summary`. Geri kalanların
hepsi ya türetilir ya da ağaçtan devralınır; yine de varsayılan yanlış
kaldığında her biri sayfa bazında değiştirilebilir.

`summary` yerini iki kez hak eder — hem gezinme ipucu, llms.txt satırı
ve arama özetidir, hem de `subtitle` yazılmadığında kapak alt başlığını
doldurur.

```oku-table
{"headers":["Alan",{"label":"Kim sağlar","filter":"chips","values":["Yazar belirler","kit.json'dan gelir","Türetilir","İsteğe bağlı"]},"Anlamı"],"rows":[["`title`",{"value":"Yazar belirler","values":["Yazar belirler"]},"Sayfanın başlığı. Makul bir varsayılanı olmayan tek alan."],["`summary`",{"value":"Yazar belirler","values":["Yazar belirler"]},"Tek satır. Gezinme ipucu, llms.txt satırı, arama özeti — ve `subtitle` yoksa kapak alt başlığı."],["`order`",{"value":"Yazar belirler","values":["Yazar belirler"]},"Site ağacındaki sıralama anahtarı. Küçük değer önce gelir; eşitlikte başlığa bakılır."],["`parent`",{"value":"Yazar belirler","values":["Yazar belirler"]},"Üst sayfanın kimliği — bu sayfayı site ağacında onun altına yerleştirir."],["`accent`",{"value":"kit.json'dan gelir","values":["kit.json'dan gelir"]},"Adlandırılmış belirteç (teal, amber, indigo, rose…) ya da herhangi bir CSS rengi. Ağacın tamamı için `kit.json` içinde bir kez verin; bir sayfa ancak gerçekten ayrıştığında değiştirsin."],["`style`",{"value":"kit.json'dan gelir","values":["kit.json'dan gelir"]},"Sayfanın [stili](#styles): `spectrum`, `calm` ya da `cards`. Ağacın tamamı için `kit.json` içinde; bir sayfa kendisi için değiştirebilir."],["`audience`",{"value":"kit.json'dan gelir","values":["kit.json'dan gelir"]},"Kapak üstveri satırında görünen serbest biçimli okuyucu etiketi. `kit.json` içinde ağacın tamamı için; bakımcıya dönük tek tük sayfada sayfa bazında değiştirilir."],["`read_time`",{"value":"Türetilir","values":["Türetilir"]},"Gövdeden dakikada 220 sözcük varsayılarak kestirilir, iki dakikanın altında hiç yazılmaz. Değiştirmek için elle verin; elle sayılmış bir değer ilk düzenlemede eskir."],["`updated`",{"value":"Türetilir","values":["Türetilir"]},"Dosyanın son işleme tarihi. Bile bile dosya sistemi değişiklik zamanı değil — taze bir kopya bütün ağacı bugün güncellenmiş gibi damgalardı. Sessiz, eğik bir satır olarak işlenir ve `date` ile aynıysa gösterilmez."],["`eyebrow`",{"value":"İsteğe bağlı","values":["İsteğe bağlı"]},"H1'in üstündeki küçük etiket. Gezinmenin zaten göstermediği bir şey söylemiyorsa yazmayın."],["`subtitle`",{"value":"İsteğe bağlı","values":["İsteğe bağlı"]},"H1'in altında tek paragraf. Yalnızca kapağın `summary` dışında bir şey söylemesi gerektiğinde lazım olur."],["`date`",{"value":"İsteğe bağlı","values":["İsteğe bağlı"]},"Yayın tarihi, olduğu gibi gösterilir — kit onu hiç ayrıştırmaz."],["`facts`",{"value":"İsteğe bağlı","values":["İsteğe bağlı"]},"En çok beş künye bilgisi; kapakta sade bir satır. Bkz. [künye](#facts)."],["`lang`",{"value":"İsteğe bağlı","values":["İsteğe bağlı"]},"Bu sayfanın BCP-47 dil kodu — `lang: tr`. Belge tek bir dilde yazılmışsa ve dosya adı bunu söylemiyorsa siz yazarsınız; çeviriler için `.<kod>.md` dosya adı bu işi görür, ama o yazım yalnızca `kit.json` kodları bildirdiğinde çalışır. Değer `<html lang>` niteliğine geçer: `text-transform: uppercase` kuralının harfi nasıl büyüttüğünü (Türkçede `i` harfi `tr` altında `İ`, başka her dilde `I` olur), ekran okuyucunun hangi sesle okuduğunu ve kitin kendi metinlerinin hangi dil tablosundan geldiğini bu belirler. Yazılmadığında türetilir: `kit.json` tek bir dil listeliyorsa o dil (`\"languages\": [\"tr\"]` — tek dilde yazılmış, dil düğmesi olmayan bir ağaç), yoksa `en`; çünkü tarayıcının davranması için niteliğin bir şey söylemesi gerekir."]]}
```

> [!TIP] Bir varsayılan nereye ait
> Bir ağacın her sayfasında aynı olan değer `kit.json` dosyasına
> aittir; on bir ayrı ön bilgi bloğunda yinelenmez. Gövdenin zaten ima
> ettiği bir değer — sayfanın okunma süresi, en son ne zaman değiştiği
> — derlemeye aittir. Bir sayfa gereksiz yere bir alan yazdığında
> `oku check` uyarır.

### Kapaktaki künye · `facts` {#facts}

Bir raporu açan kişinin aklında başlığın yanıtlamadığı bir soru vardır: iş bitti mi, ne kadar sürdü, şimdi kim ilgileniyor? `facts` bu yanıtları kapağa koyar: her biri bir ad ve bir değer, hepsi başlığın altında sade bir satırda. Bu sayfanın kendi kapağında üç tane var.

```yaml
title: Kuzey deposunda su baskını
facts: Durum=Çözüldü; Süre=3 saat 40 dk; Zarar=14 koli; İlgilenen=Depo ekibi
```

İçinde `;` ya da `=` geçen bir değer uzun biçimi ister, her bilgi bir satırda:

```yaml
facts:
  Durum: Çözüldü
  Neden: A vanası=açık; B vanası=kapalı
```

`- Durum=Çözüldü` satırlarından oluşan bir liste de olur. Beşi geçmeyin. `oku check` altıncıyı (`facts-too-many`), adı ya da değeri olmayan parçayı (`facts-unreadable`) ve kapağın zaten kendi bulduğu bir şeyi, yani okuma süresini ya da son güncelleme tarihini söyleyen bilgiyi (`facts-repeat-cover`) bildirir. Künye bilgileri arama dizininde, sayfanın `llms.txt` satırında ve `site-manifest.json` içinde de bulunur; [görüntüleyicide](#markdown-viewer) açılan bir markdown dosyası da kendi künyesini gösterir.

## Derleme çıktıları {#build}

oku build, dist/ altında her okuyucu kitlesi için bir tane olmak üzere üç ağaç üretir. Yazarların geliştirme sırasında bunu çalıştırması gerekmez — çalışma zamanı işleyicisi JSON'u doğrudan çeker — ama arama, tek dosyalık standalone kipi ve llms.txt site haritası için derleme şarttır.

```oku-step-flow
{"steps":[{"t":"dist/site/","b":"Yayına alınabilir çok sayfalı site. Her HTML ve JSON, dizin yapısı korunarak kopyalanır. Kit varlıkları dist/site/_oku/ altında toplanır. site-manifest.json, kopyalanan kitin yanında site kökünde durur — chrome.js docs kökünü _oku/ nerede duruyorsa oradan çözer ve dosyayı orada arar. Herhangi bir durağan sunucuya bırakın.","meta":"insanlar, HTTP"},{"t":"dist/standalone/","b":"Tek dosyalık çıktılar. Her HTML; kit JS'sini, CSS'ini, sayfa JSON'unu, sözlük paketini ve manifesti window.__okuManifest olarak içine gömer. Sayfa başına, çevrimdışı açılan kendi kendine yeten bir dosya — e-postaya ek olarak göndermeye hazır. Ayrı bir manifest ya da llms.txt gerekmez.","meta":"insanlar, file://"},{"t":".md kaynakları + dist/site/llms.txt","b":"İkiz bir ağaç yok: yapay zekâ ve LLM için asıl yüzey doğrudan .md sayfa kaynaklarıdır. Derleme, site kökünde manifestin yanına tek bir llms.txt site haritası bırakır (sayfa başına bir satır: URL + başlık + özet, llmstxt.org geleneği).","meta":"yapay zekâ / LLM tüketicileri"}]}
```

> [!SUCCESS] Pagefind araması — isteğe bağlı bağımlılık
> pagefind PATH üzerindeyse (brew install pagefind ya da npx pagefind), derleme ayrıca dist/site/ ağacını dist/site/pagefind/ altında dizinler. Yoksa sessizce atlar. Çerçevedeki arama düğmesi yalnızca derlenmiş sitelerde çalışır.

## Yerleşim / çerçeve — sayfa JSON'unda değil {#layout-chrome}

page-chrome, page-nav, page-toc sayfa JSON'unda değil, HTML iskeletinde tanımlanır. İskelet src/html_doc/templates/starter.html dosyasından kopyalanır ve ona genellikle dokunmazsınız.

```html
<page-chrome></page-chrome>

<div class="layout">
  <page-nav></page-nav>
  <main id="main-content"></main>
  <page-toc></page-toc>
</div>

<script>
  window.addEventListener('DOMContentLoaded', function () {
    OkuRenderer.autoBoot();
  });
</script>
```

- `<page-chrome>` — sağ üstteki sistem kümesi (arama, uyarı ve yazı boyutunu, sütun genişliğini, stili, temayı, dili ve yer tutucuları taşıyan sunum menüsü). Visual Viewport parmakla yakınlaştırma izleyicisi. Sol üst köşede, İçindekiler düğmesinin yanında bir geri düğmesi (`‹`) var; tarayıcının geri düğmesinin görünmediği yerler için, örneğin telefonun ana ekranına eklenmiş bir uygulamada açılan sayfa için. Sayfada kaç bölüm gezmiş olursanız olun, tek basış sayfadan çıkarır. Geldiğiniz sayfaya götürür; geçmişi olmayan bir sekmede sekmeyi açan sayfaya ya da ağacın giriş sayfasına. Gidecek yer yoksa çizilmez; bir çerçevenin içinde de çizilmez, çünkü orada geri dönüş yolu çevredeki sayfanındır. Sayfanın üstüne açılmış İçindekiler paneli varsa önce o kapanır.
- `<page-nav>` — İçindekiler çekmecesinin üstündeki kutulu site ağacı; site-manifest.json dosyasını okur (standalone derlemelerde gömülü window.__okuManifest değerini). Etkin sayfayı işaretler. Onu sol üstteki çerçeve şeridinde duran İçindekiler düğmesi sürer ve düğmenin ne yaptığı onu nasıl kullandığınıza bağlıdır: üzerine gelirseniz panel sayfanın üstünde belirir, bir başlık seçene ya da uzaklaşana kadar durur, metnin genişliğine dokunmaz; tıklarsanız sabitlenir, sütunu içeri alır ve anahat yanınızdayken okursunuz, vurgu da bulunduğunuz yeri izler. Sabitlenmiş panelde bir başlığa tıklamak paneli kapatmadan gezinir. 900px'in altında içeri alacak yer olmadığı için tıklama paneli yine sayfanın üstünde açar. Ağacın bir giriş sayfası varsa (oku init'in yazdığı index.html) satırların üstündeki etiket oraya götürür ve o sayfadayken işaretli olur; index.md'si olmayan bir ağaçta oraya götürecek bir satır yoktur. Alttaki bilgi satırı kit sürümünü taşır.
- `<page-toc>` — aynı sol kenar çubuğunda site ağacının altına yerleşen bölüm içindekiler listesi. Başlığı geçerli sayfanın adını gösterir; liste, işleyici oku:rendered olayını verdikten sonra main > section > h2/h3 öğelerinden kurulur. İki liste ayrı ayrı kayar ve yüksekliği önce içindekiler alır — sütunun en çok %64'ünü, kalanını ağaç — böylece uzun bir ağaç okunan sayfanın anahattını görüş alanından itemez. Ağaçtaki her satır, başlığının altında dosyanın adını gösterir. İçindekiler düğmesinin yanındaki süzgeç, yazdıkça iki listeyi de daraltır: büyük-küçük harf ve aksanlar eşitlenir (`turkiye` `Türkiye`'yi, `isik` `Işık`'ı bulur), üç harf ve üstü bir sözcük sıkı bir alt dizi olarak da eşleşebilir (`tkt` `Tüketici`'yi bulur), her sözcüğün eşleşmesi gerekir, eşleşen harfler işaretlenir ve her liste kaç girdisinin kaldığını gösterir. Aşağı ve Yukarı tuşları sonuçlar arasında gezer, Enter ilkini açar, Escape önce temizler sonra kapatır.

> [!TIP] Yerleşimi özelleştirmek
> Kitin varsayılanları bilgi tabanı sayfalarının neredeyse hepsinde çalışır. Tek seferlik sayfalarda (gezinmesiz, tek sayfalık bir çıktı) iskeletten `<page-nav>` öğesini çıkarın. O olmayınca yerleşim iki sütuna döner (içindekiler solda, v1'deki gibi). İşleyici bunu umursamaz; ona ait olan yalnızca `<main>` öğesidir.

### Ekrandaki sayfayı güncellemek · `OkuRenderer.update` {#update-in-place}

Sayfayı yeniden veren bir gömücü — her düzenlemeden sonra bir düzenleyicinin önizlemesi — `render(page)` yerine `new OkuRenderer().update(page)` çağırır. Yeni sayfayı ekran dışında kurar, işaretlemesi değişmeyen her bloğun canlı düğümünü korur ve okurun baktığı bloğu ekranda aynı yüksekliğe geri koyar. Açık bir `<details>`, bir tablonun süzgeci ve görünümü, iğnelenmiş bir grafik okuması ve çizilmiş bir diyagram, başka bir bloğa yapılan düzenlemeden etkilenmez. Geri kalan her şey `render`'dan sonraki gibidir: başlık, dil, vurgu rengi ve taşınan dosyalar yeni sayfanındır ve `oku:rendered` yayınlanır; içindekiler ve ray yeniden kurulur.

Korunan ve yeniden kurulan blok sayısını `{kept, built}` olarak döndürür; reddettiği bir sayfa için — `{k: "page"}` olmayan — `null` döndürür ve ekranı olduğu gibi bırakır. Henüz hiçbir şey çizilmemişse çizer. Verilecek sayfayı [oku preview](cli.tr.md#preview) HTML'inin yanına yazar.

### Dosyaları açan bir ana makine · `window.__okuHost` {#host}

Bir düzenleyicinin içinde gösterilen bir sayfanın bir dosyayı açmak için kitin görüntüleyicisinden daha iyi bir yeri vardır: doğru satırda düzenleyicinin kendisi. Gömücü bunu okur tıklamadan önce söyler:

```js
window.__okuHost = {
  name: 'IntelliJ IDEA',
  openFile: function (path, line, anchor) { /* dosyayı aç */ return true; },
  revealLine: function (line) { /* isteğe bağlı: imleci bu kaynak satırına koy */ },
  pageTop: function (line) { /* isteğe bağlı: okur kaydırdı; tepedeki kaynak satırı bu */ },
};
```

Kit, okurun bir dosya açtığı her yerde — bir dosya çipi, yerel bir `.md`'ye bağlantı — önce ona sorar: dosyanın tam yolunu, bir `#f/yol:120` başvurusunun andığı satırı ve `other.md#setup` gibi bir bağlantının andığı başlık kimliğini verir (olmayan `null` gelir). Kit satır yerine kimliği verir, çünkü başka bir sayfadaki başlığın satırını bulmak ana makinenin işidir: [oku preview](cli.tr.md#preview) bunu yanıtlar. `true` dışındaki her yanıt ya da bir hata kitin kendi davranışını korur; böylece bir dosyayı açamayan ana makine okuru eli boş bırakmaz. Tam yol, görüntüleyicinin gösterdiğiyle aynıdır: ağacın `dist/standalone/` dizininden açılan sayfada türetilir, loopback'teki `oku serve` tarafından bildirilir, [oku preview](cli.tr.md#preview)'ın yazdığı bir sayfada ise satır içi manifestin `root_abs` alanından okunur. Tam yolu bilmeyen bir sayfa hiç sormaz.

### Düzenleyiciyi izlemek · `OkuRenderer.scrollToLine` {#source-lines}

Bir düzenleyicinin yanında sayfa ile kaynağı birlikte kayar. `OkuRenderer.scrollToLine(line)` bir kaynak satırını (1'den başlar, kesirli olabilir) pencerenin tepesine koyar; `OkuRenderer.lineAt(y)` penceredeki bir yükseklikte hangi kaynak satırının durduğunu söyler. İki bloğun arasında konum satıra göre ara değerle bulunur; böylece uzun bir paragraf ya da kod bloğu, sayfa her blokta bir kez sıçramak yerine satırları geçtikçe kayar. İkisi de her bloğun nerede başladığını bilmek ister ve bunu yalnızca [oku preview](cli.tr.md#preview)'ın yazdığı bir sayfa taşır; başka her sayfada `scrollToLine` hiçbir şey yapmaz ve `false` döndürür, `lineAt` ise `null` döndürür. Satırlar düzenlemeyi izler: [update](#update-in-place)'ten sonra korunan bir blok yeni satırıyla yanıt verir.

Öbür yön ana makinenindir: `revealLine` varsa sayfada bir çift tıklama, imlecin altındaki kaynak satırını ona verir. Bir bağlantıda, bir denetimde ya da kendi çift tıklamasıyla yanıt veren bir grafikte vermez. `pageTop` varsa, okur sayfayı kaydırdıkça tepeye gelen kaynak satırı ona kare başına en fazla bir kez verilir; düzenleyici de onu izler. Yalnızca okurun kaydırmaları bildirilir. `scrollToLine`'ın yaptığı bir kaydırma bildirilmez; bildirilseydi düzenleyici sayfanın vardığı yere taşınır ve iki bölme birbirini kovalardı. Sayfanın kendi kendine yaptığı kaydırmalar da (bir güncellemede okurun yerini korumak, bir derin bağlantı) bildirilmez. Bir kaydırma, sayfada bir işaretçi basılı tutulurken ya da son `scrollToLine`'dan sonra sayfada yapılan bir tekerlek, tuş, işaretçi ya da dokunma hareketinin ardından bir saniye içinde okurun sayılır.

## Kesişen özellikler {#cross-cutting}

Yeni bir blok türü getirmeyen ama var olan bir bloğun nasıl işlendiğini değiştiren davranışlar.

### Veri bir dosyadan · `src` {#data-src}

Bir `oku-table` ya da `oku-chart` yükü satırlarını taşımak yerine sayfanın yanındaki bir `.csv`, `.tsv` ya da `.json` dosyasını adlandırabilir: `{"src":"data/orders.csv"}`. 300 satırlık bir tablo böylece tek satırlık JSON değil, bir düzenleyicinin ve bir farkın okuyabildiği bir dosya olur. Derleme dosyayı okur ve satırları sayfaya koyar; teslim edilen sayfa hiçbir şey indirmez. Tablo dosyanın ilk satırını başlık sayar; grafiğin kayıtları `src_field` alanını doldurur. Çalışan örnekler her yapı taşının yanında: [satırlar bir dosyadan](tables.tr.md#tables-src) ve [kayıtlar bir dosyadan](charts.tr.md#chart-src). `oku spec data` iki biçimi de yazdırır; `oku check` eksik ya da proje dışındaki dosyayı hata olarak bildirir. Aynısı, sayfanın bir `#f/` çipiyle görüntüleyicide açtığı markdown dosyası için de geçerlidir: derleme, o dosyanın `src` satırlarını dosyanın kendi yerinden okur ve sayfanın içinde taşır; çünkü görüntüleyici dosyayı tarayıcıda çizer ve tarayıcıda hiçbir şey bir dosyayı okuyamaz. Satırlar taşınamadığında (veri dosyası yoksa, proje dışındaysa, okunamıyorsa ya da çok büyükse) blok, dosyayı ve nedenini söyleyen bir kart çizer.

### Kaldığın yerden devam {#resume}

Uzun bir sayfayı yarıda bırakıp sonra yeniden açan okur, başlığın altında bir bağlantı görür: *Okumaya devam: Bölüm 7*. Dokununca o bölüme gider; okur dokunmadan hiçbir şey kımıldamaz, çünkü bir URL'den açılan sayfa o URL'deki sayfadır. Kapat düğmesi yeri unutur. Yer, tarayıcının kendi deposunda sayfa başına, sayfanın yoluyla tutulur; böylece aynı ağaçtan dosya olarak açılan sayfalar birbirine karışmaz. Yalnızca okur sayfanın onda birini geçmişse, sayfa birkaç ekran uzunluğundaysa ve okuru bir bağlantı ya da geri yüklenen kaydırma zaten bir yere getirmemişse önerilir. Bölüm kaldırılmışsa bağlantı sayfanın aynı oranını önerir; ama yalnızca sayfa başka türlü değişmemişse. Yazılacak bir şey yok: her sayfada vardır.

### ext-ref üzerinden kaynak kartları {#ext-ref-cards}

Var olan `ext-ref` girdileri, türüne göre renklenen kaynak kartlarına kendiliğinden yükselir (paper / rfc / release / blog / other). Tür, extref girdisinden okunur ya da bağlantının alan adından çıkarılır. Satır içi kaynak metni, noktalı alt çizgisinde türün rengini alır; üzerine gelince açılan kart tür tonunda bir simge, tek aralıklı bir alan adı rozeti, isteğe bağlı yazar + tarih satırı ve bir özet taşır.

Satır içi örnek — kartı görmek için herhangi bir kaynağın üzerine gelin: özgün anlık görüntü yalıtımı savunması için [Iceberg makalesi](#x/Iceberg paper), HTTP sorun ayrıntıları biçimi için [RFC 9457](#x/RFC 9457), motorlar arası sıralama düzenleri için [Iceberg 1.4 sürümü](#x/Iceberg 1.4 release).

### Toplanan kaynaklar · `[@id]` {#references}

Kaynak gösteren bir sayfa onları numaralar ve sonunda listeler; bir makalenin yaptığı gibi. Basılı sayfa da bunu ister, çünkü kâğıtta imleç bir şeyin üzerine gelemez. Kaynaklar tek bir ```` ```oku-references ```` çitinde durur; her girdi bir ext-ref girdisinin alanlarını (`name`, `link`, `author`, `published`, `summary`, `type`) ve bir atfın andığı `id` alanını taşır. Çit, listeyi durduğu yere çizer; onu sayfanın kendi başlığının altına koyun, böylece başlık sayfanın dilinde olur ve içindekilerde görünür.

Cümle içindeki `[@id]` bir kaynağa atıf yapar ve "[N]" çizer; `[@a; @b]` iki kaynağa atıf yapar ve "[1, 2]" çizer. Numaralar, çitin kaynakları hangi sırayla verdiğine bakmadan ilk atıf sırasını izler. Her numara listedeki satırına bağlanır; satır da kaynağın ilk anıldığı yere geri bağlanır. Numaranın üzerine gelince kaynağın kartı açılır; bir ext-ref'in gösterdiği kartın aynısıdır. Atıflar tablolarda ve kart metinlerinde de çalışır. `oku check`, hiçbir kaynağa varmayan atfı (`citation-dangling`; düz metin olarak kalır), hiçbir atfın anmadığı kaynağı (`reference-unused`; anılanlardan sonra listede kalır) ve iki kaynağa verilmiş tek kimliği (`reference-duplicate`) bildirir. Bir ext-ref (`[etiket](#x/id)`) olduğu gibi kalır: ortak bir kayıttaki kaynak için numarasız bir kart. Sayfa her savın nereden geldiğini, okurun tarayabileceği ya da basabileceği bir listede söylemeliyse kaynakları kullanın.

````markdown
Dağıtık bir sistemdeki olayların yalnızca kısmi bir sırası vardır [@lamport78]; bir HTTP hatasının standart bir gövdesi vardır [@rfc9457].

## Kaynaklar

```oku-references
{"items":[{"id":"lamport78","name":"Time, Clocks, and the Ordering of Events in a Distributed System","author":"Leslie Lamport","published":"1978","link":"https://doi.org/10.1145/359545.359563","type":"paper"},{"id":"rfc9457","name":"Problem Details for HTTP APIs","published":"2023","link":"https://www.rfc-editor.org/rfc/rfc9457","summary":"Bir HTTP hata gövdesinin JSON biçimi."}]}
```
````

Çizilmiş hâli — dağıtık bir sistemdeki olayların yalnızca kısmi bir sırası vardır [@lamport78]; bir HTTP hatasının standart bir gövdesi vardır [@rfc9457]; ilk kaynak burada yeniden anılıyor [@lamport78; @rfc9457].

```oku-references
{"items":[{"id":"lamport78","name":"Time, Clocks, and the Ordering of Events in a Distributed System","author":"Leslie Lamport","published":"1978","link":"https://doi.org/10.1145/359545.359563","type":"paper"},{"id":"rfc9457","name":"Problem Details for HTTP APIs","published":"2023","link":"https://www.rfc-editor.org/rfc/rfc9457","summary":"Bir HTTP hata gövdesinin JSON biçimi."}]}
```

### Birlikte vurgulanan çiftler · [data-bind] {#data-bind}

Herhangi iki bloğa `bind: "step-3"` ekleyin; biri üzerine gelindiğinde ya da odaklandığında ikisi birden parlar. Birine tıklayın — ekran dışında kalan eşi görünür alana kayar. Çift başına tek satırlık katılım; tür değişikliği gerekmez.

Satır içi örnek — bu paragrafın üzerine gelin ya da odaklanın, aşağıdaki callout eşzamanlı olarak renklenir. İkisi aynı data-bind anahtarını paylaşır.

> [!TIP] Eşlenmiş callout
> Yukarıdaki paragrafın üzerine gelmek bu callout'un kenarlığını yakar. Bu callout'un üzerine gelmek paragrafı yakar. Aynı anahtar, iki yön.

### Şekil ve tablo numaraları · `[](#id)` {#figure-numbers}

Metnin sözünü ettiği şekle bir numara verilir. `caption` ya da `id` taşıyan bir diyagram, grafik, grafik ızgarası, görsel ya da svg "Şekil N" olur; bunlardan birini taşıyan tablo "Tablo N" olur. Her sayfada ikisinin de kendi sayacı vardır ve belge sırasını izler. Numara alt yazının başında, eğik değil dik harfle, alt yazının kendi sözcüklerinden önce gelir. Tablonun alt yazısı tablonun üstünde, şeklinki altında durur. Bir görselin, bir mermaid çitinin ya da `oku-chart`, `oku-chart-grid`, `oku-table`, `oku-diagram` çitlerinden birinin hemen ardından gelen, tek başına eğik bir satır onun alt yazısıdır; kimliği varsa ardına yazılır: `*Bölgeye göre gecikme.* {#fig-latency}`. Yükte `caption` varsa o geçerlidir ve satır paragraf olarak kalır. Bir görsel, köşesindeki düğmeyle ya da üstüne tıklayınca (telefonda dokununca) büyük açılır; bağlantı olan bir görsel bağlantısına gider.

Kendi sözcüğü olmayan bir bağlantı, `[](#id)`, gösterdiği şeyi söyler: o tablo için "Tablo 1", o şekil için "Şekil 2", bir bölüm için başlığı. Başvuru adını andığı şekilden önce gelebilir; üstüne başka bir şekil eklendiğinde de şekli izler. JSON yükünde şekil `"id"` ve `"caption"` alır. Mermaid çitinin ya da bir görselin altında tek başına duran eğik satır alt yazıdır, kimliği de o taşır: `*Akış.* {#flow}`. Görsel kendi satırında tek başına durur; alt yazı hemen altında ya da bir boş satır sonra gelir. Kimliği olan bir formül kendi sayacından "(N)" alır, başvurusu da "(N)" der ([math](#math)). Sözcükler sayfanın dilini izler (İngilizce sayfada "Figure 2"); kenar şeridi de numaralı bir şekli numarasıyla anar. Hiçbir yere varmayan `[](#id)`, `oku check` içinde satırıyla bir hata olan `xref-dangling` olur; çünkü cümle "Şekil 2" demek isterken `#id` gösterir. Şeklin kimliği başlık kimlikleriyle aynı ad alanını paylaşır.

````markdown
Çalıştırma maliyeti [](#ref-costs) içinde.

```oku-table
{"id":"ref-costs","caption":"Çalıştırma başına maliyet.","headers":["çalıştırma","maliyet"],"rows":[["gecelik","4 dk"],["sürüm","11 dk"]]}
```
````

Çizilmiş hâli — çalıştırma maliyeti [](#ref-costs) içinde.

```oku-table
{"id":"ref-costs","caption":"Çalıştırma başına maliyet.","headers":["çalıştırma","maliyet"],"rows":[["gecelik","4 dk"],["sürüm","11 dk"]]}
```

### Değişiklik imleri · `oku build --changes-since` {#change-marks}

`oku build --changes-since <rev>`, her sayfada aynı dosyanın `<rev>` git sürümünden farklı olan bloklarını imler. İmli bloğun sol kenar boşluğunda sakin bir vurgu çizgisi durur; metnin hiçbir satırı kaymaz. Böyle bir sayfada sunum menüsüne bir Değişiklikler satırı eklenir ve okur imleri oradan gizleyebilir. Bu seçenek olmadan yapılan derleme bunların hiçbirini taşımaz.

Bu bir derleme seçeneğidir, çünkü geçmiş yalnızca orada bulunur. Derlenmiş sayfa `file://` üzerinden ya da git'ten habersiz bir sunucudan açılır; kit de ağdan hiçbir şey istemez. Bu yüzden yanıtın sayfanın içinde taşınması gerekir. Sayfa neyle karşılaştırıldığını söyler (menü satırında commit ve tarihi), onu derleyen makinedeki hiçbir yolu ise anmaz.

Blok, boş satırlar arasındaki kaynak satırları dizisidir; çitli blok, içinde kaç boş satır olursa olsun tek dizidir. Her boşluk dizisi tek boşluğa indirildiğinde metinleri aynı olan iki blok aynıdır; böylece yeniden kırılmış bir paragraf ya da yeniden hizalanmış bir tablo değişiklik sayılmaz. Güncel dosyanın bir bloğu, eski dosyada onunla eşleşen blok yoksa imlenir. Silinmiş bloğun sayfada imlenecek yeri kalmadığından sayfa onu sayar (`m._changes.removed`), çizmez. `<rev>` sürümünde hiç bulunmayan dosya baştan sona yenidir, bu yüzden bütün blokları imlenir. Satırlarını bir dosyadan (`src`) okuyan tablo ya da grafik, o dosya değiştiğinde de imlenir. Commit olmayan bir sürüm ya da git deposu dışındaki bir ağaç, derlemeyi bir iletiyle durdurur.

### Son okumanızdan beri {#since-last-read}

Uzun bir sayfaya geri dönen okur, son ziyaretinden bu yana hangi blokların değiştiğini görür: her birinin sol kenar boşluğunda değişiklik imlerindeki çizgi belirir. Böyle bir sayfada sunum menüsüne bir *Son ziyaretten beri* satırı eklenir; satır sayıyı söyler ve imleri gizler. Yazılacak bir şey yok: her uzun sayfada vardır.

Tarayıcı her sayfa için yalnızca blok özetlerinden oluşan bir liste tutar; sayfanın tek bir sözcüğünü tutmaz. Bir bloğun özeti, kit çevresine bir şey çizmeden önce okunan, boşlukları daraltılmış sözcüklerinin karmasıdır; kitin eklediği sözcükler ("Şekil 3", "Dipnotlar") buna girmez. Böylece metni aynı kaldıkça blok her yeniden derlemede, iki ağaçta da, arayüzün iki dilinde de aynı bloktur. Özeti son ziyaretin listesinde olmayan blok yenidir ya da düzenlenmiştir. Yalnızca yeri değişen blok özetini korur ve imlenmez; kaldırılan bloğun imlenecek bir yeri kalmaz. Aynı sekmede yeniden yüklemek yine önceki ziyaretle karşılaştırır. İmler ilk ziyarette, 8 bloktan ya da 3.000 karakterden kısa sayfada, bir düzenleyicinin önizlemesinde ve sayfanın yarısından fazlası değiştiğinde çizilmez; her bloğun yanındaki bir çizgi hiçbir şey söylemez. Baskıya da çıkmazlar. Liste, en son okunan 40 sayfa için, sayfanın yoluna göre tutulur.

### Son güncelleme satırı {#meta-updated}

`meta.updated`, kapak üstveri satırının altında sessiz, eğik bir satır olarak işlenir. Salt güven işareti — okuyucu sayfanın ne kadar taze olduğunu bir bakışta anlar.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"page\",\n  \"title\": \"Notum\",\n  \"meta\": {\n    \"date\": \"2026-05-10\",\n    \"updated\": \"2026-05-18\",\n    \"read_time\": \"~3 dk\"\n  },\n  \"blocks\": [ ... ]\n}","lang":"json"},"output":"<div style=\"padding:14px 16px; background:var(--surface-2); border:1px solid var(--border-soft); border-radius:10px; line-height:1.5;\"><div style=\"font:600 22px var(--font-display); color:var(--text); margin-bottom:6px;\">Notum</div><div style=\"font-size:12.5px; color:var(--text-soft); letter-spacing:0.02em;\">~3 dk okuma · 2026-05-10</div><div style=\"margin-top:4px; font-size:11.5px; color:var(--text-faint); font-style:italic; letter-spacing:0.02em;\">Son güncelleme 2026-05-18</div></div>"}
```

### Okuyucu yer tutucuları · `{{key}}` {#personalization}

Bir proje anahtarları `kit.json` içinde bir kez bildirir; okuyucu bunları sunum menüsünden doldurur ve her sayfa onun değerlerine geçer.

```json
{"personalization": [
  {"key": "apiKey",    "label": "API Key",    "default": "sk_test_...", "type": "password"},
  {"key": "projectId", "label": "Project ID", "default": "proj_demo"}
]}
```

Hiçbir şey bildirmezseniz hiçbiri çalışmaz — Yer tutucular satırı yalnızca projenin anahtarı olduğu yerde görünür, ki bu dil düğmesinin izlediği kuralın aynısı. Değerler `localStorage` içinde `oku-personalization` altında kalır: hesap yok, sunucu yok, derleme adımı da yok; yani değiştirme, önceden gömülmek yerine okuma anında olur.

Değiştirme `<pre>`, `<code>` ve `<kbd>` öğelerine kendiliğinden ulaşır, dolayısıyla bir kod örneği için katılım gerekmez — içine `{{apiKey}}` yazmak yeterlidir. Akan düzyazı ise katılıma bağlıdır, çünkü bir sayfa yazarın şablon olarak kastetmediği sözcüklerle doludur: paragrafı `okc-personalize-target` taşıyan bir adacığa sarın. Düzyazıda değiştirilen her değer, üzerine gelindiğinde anahtarını söyleyen bir span içinde görünür; böylece okuyucu hangi metnin kendisine, hangisinin belgeye ait olduğunu ayırt edebilir. Vurgulanmış bir kod bloğunun içinde ise değer yerleşir ama span korunmaz — Prism bir bloğu kendi metninden yeniden kurar, dolayısıyla kod olmayan hiçbir şey orada hayatta kalmaz.

<div class="okc-personalize-target">

İsteği `{{projectId}}` projesine `{{apiKey}}` ile gönderin — bu projenin o anahtarları bildirdiği her yerde ikisi de okuyucunun kendi değerleridir.

</div>

### Stiller {#styles}

Stil, sayfanın bütün görünüşüdür: yazı yüzleri, renkleri ve bölümlerin yerleşimi. Her stil hem açık hem koyu temada ve her vurgu rengiyle çalışır.

```oku-table
{"headers":["`style`","Sayfa nasıl görünür","En çok yakıştığı metin"],"rows":[["`spectrum`","Öntanımlı stil. Mavi-gri sayfa üzerinde renkli bir kapak ve beyaz bölüm kartları; her bölümün ve içindekiler satırının kendi rengi vardır. Tek bir serifsiz yazı yüzü.","Okurun içinde gezindiği bir başvuru sayfası ya da kılavuz"],["`calm`","Metin doğrudan sayfanın üstünde durur, yalnızca şekiller ayrı yüzeylerdedir. Tek vurgu rengi, ince çizgiler, okuma için serifli bir yüz.","Baştan sona okunan uzun bir metin"],["`cards`","Beyaz bölüm kartlarının üstünde büyük bir başlık; renkli zeminli özet ve bilgi kutuları. Tek vurgu rengi, okuma için serifli bir yüz.","Asıl sözünü ilk ekranda söyleyen bir rapor"]]}
```

Ağacın tamamı için `kit.json` içinde bir kez, tek bir sayfa için ön bilgisinde verilir; o sayfada ön bilgi geçerlidir:

```yaml
---
title: Saha notları
style: calm
---
```

Son sözü okur söyler: sunum menüsündeki *Stil* satırı ikisinin de önüne geçer ve tarayıcıda hatırlanır. *Otomatik*, yazarın seçimine döner. Kitte bulunmayan bir ad yok sayılır, `oku check` bunu `style-unknown` koduyla bildirir.

Yeni bir stil kitte iki değişiklik ister: `chrome.css` ile ayrıştığı yerleri `[data-oku-style="<ad>"]` altında yazan bir stil dosyası, `kit/styles/<ad>.css`, ve `chrome-boot.js` dosyasının başındaki kayıt listesinde bir satır. `@font-face` kurallarının adlandırdığı yazı tipleri ötekiler gibi indirilir ve taşınır; karşıtlık ve dar ekran sınamaları da yeni stili kendiliğinden kapsar.

### Uyarı kutusu eşadları {#admonition-aliases}

Callout `type` alanı hem kitin özgün adlarını (`warn / warning / danger / success / neutral`) hem de sektörde yerleşik eşadları (`note / tip / info / caution`) kabul eder. Aşağıdaki her satır, iki ayrı sözcük dağarcığından ulaşılan aynı asıl biçimlendirmedir.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"note\",\n  \"title\": \"note · neutral eşadı\",\n  \"content\": \"...\"\n}","lang":"json"},"output":"> [!NOTE] note · neutral eşadı\n> `type: \"note\"`, `type: \"neutral\"` ile aynı okunur — genel bilgilendirme tonu."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"tip\",\n  \"title\": \"tip · success eşadı\",\n  \"content\": \"...\"\n}","lang":"json"},"output":"> [!TIP] tip · success eşadı\n> `type: \"tip\"`, `type: \"success\"` ile eşleşir — olumlu öneri için yeşil vurgu."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"info\",\n  \"title\": \"info\",\n  \"content\": \"...\"\n}","lang":"json"},"output":"> [!INFO] info · bilgilendirme tonlu neutral eşadı\n> Yüzeyi neutral ile aynı; ayrılmış ad, Docusaurus / Mintlify alışkanlıklarını bozmadan bırakır."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"caution\",\n  \"title\": \"caution · warning eşadı\",\n  \"content\": \"...\"\n}","lang":"json"},"output":"> [!CAUTION] caution · warning eşadı\n> Kehribar kenarlık ve simge; `type: \"warning\"` ile aynı görünür."}
```

[^ref-demo]: Tanımlar sayfanın herhangi bir yerinde durabilir — işleyici hiçbir şey üretmeden önce hepsini toplar, sonra kullanılanları burada listeler.

[pagefind-site]: https://pagefind.app "Pagefind"
