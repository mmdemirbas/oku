---
title: Tablolar
eyebrow: Başvuru · tablolar
order: 22
summary: tablo yapı taşı — düz satırlar, gruplanmış satırlar, etiket süzgeçleri, pano / kanban görünümü, yapışkan başlıklar, sütun genişliği ayarı.
parent: reference
---

## Tablo yapı taşı {#tables}

### table {#table}

Birinci sınıf JSON tablosu. İki biçimi vardır: düz `rows` ya da gruplanmış `groups`. Gerçek bir `<table>` olarak işlenir, yanında da bir denetim çubuğu gelir (süzme kutusu, sayaç, Tablo / Liste / Kart görünüm düğmesi, yapışkan başlık, tam genişliğe oturma). Nesne biçiminde yazılan başlıklar ve hücreler, çok değerli hücrelerle çalışan etiket süzgeçleri tanımlar; gruplar katlanabilir. Bir başlığın `status` eşlemesi, o sütunun değerlerini renk kodlu durum rozetlerine çevirir (`good` / `warn` / `bad` / `info` / `neutral`) — eşlemeyi yazar kendi değerleriyle kurduğu için renk dili her dilde aynı kalır.

### Düz satırlar {#tables-flat}

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"headers\": [\n    \"Aşama\",\n    { \"label\": \"Durum\",\n      \"status\": { \"done\": \"good\", \"in-progress\": \"warn\", \"queued\": \"neutral\" } },\n    \"Süre\"\n  ],\n  \"rows\": [\n    [\"Planlama\",   \"done\",         \"1 gün\"],\n    [\"Geliştirme\", \"done\",         \"3 gün\"],\n    [\"Test\",       \"in-progress\",  \"2 gün\"],\n    [\"Yayın\",      \"queued\",       \"—\"]\n  ]\n}","lang":"json"},"output":{"k":"table","headers":["Aşama",{"label":"Durum","status":{"done":"good","in-progress":"warn","queued":"neutral"}},"Süre"],"rows":[["Planlama","done","1 gün"],["Geliştirme","done","3 gün"],["Test","in-progress","2 gün"],["Yayın","queued","—"]]}}
```

### Sütunda çubuk ve küçük çizgi {#tables-show}

Başlığa `show` yazınca sütun çizilir. `"bar"` her sayının yanına bir çubuk koyar; `"line"` bir sayı listesini küçük bir çizgiye çevirir. Sayılar metin olarak kalır; sıralama, süzme, iki kopyalama düğmesi ve öteki üç görünüm eskisi gibi çalışır.

```oku-example
{"code":{"k":"code","src":"```oku-table\n{\n  \"headers\": [\n    \"Ürün\",\n    {\"label\": \"Günlük satış\", \"show\": \"bar\"},\n    \"Değişim\",\n    {\"label\": \"Son 12 hafta\", \"show\": \"line\"}\n  ],\n  \"rows\": [\n    [\"Simit\", 412, \"+18\", [352, 361, 349, 370, 358, 366, 381, 377, 390, 396, 405, 412]],\n    [\"Ekmek\", 388, \"-4\", [401, 399, 404, 396, 398, 393, 395, 391, 394, 389, 390, 388]],\n    [\"Poğaça\", 236, \"+31\", [180, 176, 184, 179, 188, 183, 192, 201, 207, 219, 228, 236]],\n    [\"Açma\", 174, \"-22\", [171, 175, 182, 196, 231, 268, 254, 226, 203, 190, 181, 174]],\n    [\"Börek\", 121, \"+9\", [96, 118, 99, 124, 101, 119, 104, 126, 103, 122, 108, 121]]\n  ]\n}\n```","lang":"markdown"},"output":{"k":"table","headers":["Ürün",{"label":"Günlük satış","show":"bar"},"Değişim",{"label":"Son 12 hafta","show":"line"}],"rows":[["Simit",412,"+18",[352,361,349,370,358,366,381,377,390,396,405,412]],["Ekmek",388,"-4",[401,399,404,396,398,393,395,391,394,389,390,388]],["Poğaça",236,"+31",[180,176,184,179,188,183,192,201,207,219,228,236]],["Açma",174,"-22",[171,175,182,196,231,268,254,226,203,190,181,174]],["Börek",121,"+9",[96,118,99,124,101,119,104,126,103,122,108,121]]]}}
```

- **Çubukların ölçeği ortaktır**: sıfırdan sütunun en büyük değerine kadar. Süzmek satır gizler, hiçbir çubuğun boyunu değiştirmez. Eksi değerler sıfır çizgisinin soluna uzar. Boş ya da sayı olmayan hücre çubuk almaz.
- **Her çizginin ölçeği kendinindir.** Satırın büyüklüğünü değil, gidişini gösterir. Üzerine gelince, dokununca ya da Tab ile ulaşınca ilk, son, en küçük ve en büyük değer ile değişim okunur; ekran okuyucu da aynısını söyler.
- **Çizgi sütunu değişime göre sıralanır**: ilk değerden sona, ilk değere oranla. Boş hücreler iki yönde de sonda kalır; bütün sayı sütunlarında böyledir.
- `src` ile gelen dosyada çizgi hücresi, aralarında boşluk olan sayılardır.

Bir sütunun çizemediğini `oku check`, `table-show` koduyla bildirir: çubuk sütunundaki bir sözcük, bir sütunda iki ayrı birim, çizgi sütununda listesi olmayan bir hücre.

### Ne taşıdığını bilen sütunlar {#tables-types}

Yazılacak bir şey yok: kit, düz markdown tablosunun da `oku-table`'ın da her sütununu okur ve bulduğunu çizer.

| İş | Öncelik | Tutar | Değişim | Fatura | Durum |
|---|---|---|---|---|---|
| Çatı onarımı | Kritik | 48.500 | +1.200 | Evet | Takıldı |
| Su tesisatı | Yüksek | 21.300 | -850 | Evet | Bitti |
| Elektrik panosu | Yüksek | 2.100 | +90 | Hayır | Sürüyor |
| Boya | Orta | 9.400 | 0 | Hayır | Riskli |
| Perde | Düşük | 850 | -40 | Hayır | Başlamadı |

- **Sayılar** başlıklarıyla birlikte sağda, basamakları alt alta durur. Türkçe ve İngilizce ayırıcılar, işaretler, `%`, para birimleri ve yaygın ölçü birimleri okunur; kısa çizgi boş hücredir. Her hücre sayı olmalı, hepsi aynı birimde olmalıdır. Bütün değerler işaretliyse bir ok yukarıyı ya da aşağıyı gösterir.
- **Düzeyler ve durumlar**, başlık bunu söylüyorsa (önem, öncelik, risk, durum; *severity, risk, priority, status*) ve kit bütün değerleri tanıyorsa nokta alır. Sözcük hep yerinde kalır.
- **Evet ile Hayır** dolu ve boş nokta alır, renk almaz: "evet" her zaman iyi haber değildir.
- **Rakamla yazılmış adlar solda kalır**: yıllar, sürümler, tarihler, telefon numaraları, sıfırla başlayan kodlar, 1, 2, 3 diye sayan sütunlar, başlığı *no*, *kod*, *port* ya da *sürüm* gibi bir sözcükle biten sütunlar, kod ya da bağlantı olarak yazılmış her şey.

Kendi yazdığınız hizalama geçerlidir: markdown tablosunda `:---`, `:---:` ya da `---:`, `oku-table` başlığında `"align"`. Bir tabloyu olduğu gibi çizdirmek için markdown tablosunun üstündeki satıra `<!-- oku-table: plain -->`, `oku-table` yüküne `"types": false` yazın.

### Satırlar bir dosyadan {#tables-src}

Uzun bir tablo tek satırlık JSON değil, bir dosyadır. `src` sayfanın yanındaki bir `.csv`, `.tsv` ya da `.json` dosyasını adlandırır: ilk satır başlıklar, geri kalan her satır bir satırdır; her hücre metniyle alınır ve yükte yazılmış bir hücre gibi markdown olarak okunur. Başlığı `;` ile ayrılmış bir `.csv`, yani ondalık ayırıcının virgül olduğu yerde hesap tablosunun kaydettiği dosya, öyle okunur. `.json` dosyası bir satır listesi ya da nesne listesidir; nesnelerde her anahtar bir sütun, `null` boş bir hücre olur. Bir sütuna çip süzgeci, durum eşlemesi ya da `wrap` gerekiyorsa `headers` yükte de verilir; dosyanın ilk satırı o zaman atlanır. Derleme satırları sayfaya koyar, böylece teslim edilen iki ağaç da hiçbir şey indirmeden açılır. `oku check` eksik dosyayı, proje dışındakini, ayrıştırılamayanı ya da 2 MB'ı aşanı, düzensiz satırları ve `src` yanında satır içinde yazılmış satırları bildirir. `oku spec data` iki biçimi de yazdırır.

```oku-example
{"code":{"k":"code","src":"```oku-table\n{\"src\":\"data/orders.csv\"}\n```","lang":"markdown"},"output":{"k":"table","src":"data/orders.csv"}}
```

### Grup başına sayımla gruplanmış satırlar {#tables-grouped}

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"headers\": [\"Motor\", \"Depolama\", \"Lisans\"],\n  \"groups\": [\n    { \"title\": \"Lakehouse biçimleri\",\n      \"rows\": [\n        [\"Apache Iceberg\", \"Nesne deposu\", \"Apache 2.0\"],\n        [\"Delta Lake\",     \"Nesne deposu\", \"Apache 2.0\"]\n      ]\n    },\n    { \"title\": \"Sorgu motorları\",\n      \"rows\": [[\"Trino\", \"Takılabilir\", \"Apache 2.0\"]]\n    }\n  ]\n}","lang":"json"},"output":{"k":"table","headers":["Motor","Depolama","Lisans"],"groups":[{"t":"Lakehouse biçimleri","rows":[["Apache Iceberg","Nesne deposu","Apache 2.0"],["Apache Hudi","Nesne deposu","Apache 2.0"],["Delta Lake","Nesne deposu","Apache 2.0"]]},{"t":"Sorgu motorları","rows":[["Trino","Takılabilir","Apache 2.0"],["Presto","Takılabilir","Apache 2.0"]]}]}}
```

### Etiket süzgeçleri ve çok değerli hücreler {#tables-chips}

Başlıklar `filter: "chips"` ile sabit bir etiket kümesi tanımlayabilir; hücreler de bir ya da birden çok etiket değerine ait olmak için `{ value, values }` nesne biçimini kullanır. Sütunlar arasında VE, bir sütunun içinde VEYA geçerlidir. Metin süzgeciyle birlikte çalışır.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"headers\": [\n    \"Motor\",\n    { \"label\": \"Etiketler\", \"filter\": \"chips\",\n      \"values\": [\"lakehouse\", \"streaming\", \"query\"] },\n    { \"label\": \"Olgunluk\", \"filter\": \"chips\",\n      \"values\": [\"incubating\", \"ga\", \"experimental\"] }\n  ],\n  \"rows\": [\n    [\"Apache Iceberg\",\n      { \"values\": [\"lakehouse\"] },\n      { \"value\": \"GA\", \"values\": [\"ga\"] }],\n    [\"Apache Paimon\",\n      { \"values\": [\"lakehouse\", \"streaming\"] },\n      { \"value\": \"Kuluçkada\", \"values\": [\"incubating\"] }],\n    [\"Trino\",\n      { \"values\": [\"query\"] },\n      { \"value\": \"GA\", \"values\": [\"ga\"] }]\n  ]\n}","lang":"json"},"output":{"k":"table","headers":["Motor",{"label":"Etiketler","filter":"chips","values":["lakehouse","streaming","query","metadata"]},{"label":"Olgunluk","filter":"chips","values":["incubating","ga","experimental"]}],"rows":[["Apache Iceberg",{"values":["lakehouse","metadata"]},{"value":"GA","values":["ga"]}],["Apache Hudi",{"values":["lakehouse","streaming"]},{"value":"GA","values":["ga"]}],["Delta Lake",{"values":["lakehouse"]},{"value":"GA","values":["ga"]}],["Apache Paimon",{"values":["lakehouse","streaming"]},{"value":"Kuluçkada","values":["incubating"]}],["Trino",{"values":["query"]},{"value":"GA","values":["ga"]}],["Apache Flink",{"values":["streaming"]},{"value":"GA","values":["ga"]}],["Pulsar Functions",{"values":["streaming","metadata"]},{"value":"Deneysel","values":["experimental"]}]]}}
```

### Pano görünümü: kanban şeritleri, bildirilen sırayla {#tables-board}

Tablo bloğuna `view: "board"` yazın; sayfa doğrudan kanban şeritleriyle açılır — satırlar karta dönüşür ve grup sütununun her ayrı değeri için bir şerit açılır. Şerit sırasını sabitlemek için sütun başlığına `boardOrder` ekleyin; eklemezseniz şeritler ilk görülme sırasına dizilir ve bu, istediğiniz kanban akışına pek uymaz. Satır verisinde geçen ama `boardOrder` içinde bulunmayan değerler sona alınır, böylece yazar eksiği fark eder. Öteki görünümler (Tablo / Liste / Kart) görünüm düğmesinde bir tıklama uzaktadır.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"view\": \"board\",\n  \"headers\": [\n    \"İş\",\n    { \"label\": \"Durum\",\n      \"boardOrder\": [\"queued\", \"in-progress\", \"blocked\", \"done\"] }\n  ],\n  \"rows\": [\n    [\"Sürüm etiketini oluştur\",       \"queued\"],\n    [\"CI dizeyini bağla\",             \"in-progress\"],\n    [\"Tedarikçi güvenlik incelemesi\", \"blocked\"],\n    [\"Kimlik katmanını taşı\",         \"done\"],\n    [\"RFC taslağını yaz\",             \"in-progress\"],\n    [\"Değişiklik günlüğünü güncelle\", \"queued\"]\n  ]\n}","lang":"json"},"output":{"k":"table","view":"board","headers":["İş",{"label":"Durum","boardOrder":["queued","in-progress","blocked","done"]}],"rows":[["Sürüm etiketini oluştur","queued"],["CI dizeyini bağla","in-progress"],["Tedarikçi güvenlik incelemesi","blocked"],["Kimlik katmanını taşı","done"],["RFC taslağını yaz","in-progress"],["Değişiklik günlüğünü güncelle","queued"]]}}
```

### Çok satırlı hücreler için sütun bazında sarma {#tables-wrap}

Başlık nesnesine `wrap: true` yazdığınızda o sütundaki hücreler kaynaktaki satır sonlarını (`\n`) olduğu gibi korur. Anlatı taşıyan sütunlarda kullanın — tasarım notları, ödünleşimler, hata iletisi gövdeleri — hücrenin içeriği tek satır yerine kısa bir paragraf olarak okunur.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"headers\": [\n    \"Seçenek\",\n    { \"label\": \"Ödünleşim\", \"wrap\": true }\n  ],\n  \"rows\": [\n    [\"Veritabanının sahtesini kullan\",\n     \"CI'da hızlı.\\nGerçek SQL hatalarını kaçırır.\\nGeçen çeyrekteki şema göçü bozulması sahtenin arasından sızdı.\"],\n    [\"Testcontainers\",\n     \"Kurulumu yavaş (~3 sn/test).\\nŞema ve sürücü davranışını yakalar.\\nDocker gerektirir.\"]\n  ]\n}","lang":"json"},"output":{"k":"table","headers":["Seçenek",{"label":"Ödünleşim","wrap":true}],"rows":[["Veritabanının sahtesini kullan","CI'da hızlı.\nGerçek SQL hatalarını kaçırır.\nGeçen çeyrekteki şema göçü bozulması sahtenin arasından sızdı."],["Testcontainers","Kurulumu yavaş (~3 sn/test).\nŞema ve sürücü davranışını yakalar.\nDocker gerektirir."]]}}
```
