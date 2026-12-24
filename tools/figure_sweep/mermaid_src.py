"""Mermaid sources for the audit: (minimal, stress) per diagram type.

Synthetic data only. The stress variants carry what an author writes in a
real document: long Turkish labels, many nodes, link labels, notes, kit
tokens in classDef.
"""

LONG_TR = "Kullanıcı oturum açma isteğini doğrular"

MERMAID: dict[str, tuple[str, str]] = {
    "flowchart": (
        "flowchart LR\n  A[Başla] --> B{Geçerli mi?}\n  B -->|evet| C[Kaydet]\n  B -->|hayır| D[Reddet]",
        "flowchart TB\n"
        "  classDef ok fill:var(--series-1-soft),stroke:var(--series-1),color:var(--text)\n"
        "  classDef bad fill:var(--series-4-soft),stroke:var(--series-4),color:var(--text)\n"
        "  subgraph g1[İstemci katmanı — tarayıcı ve mobil uygulama]\n"
        f"    A[{LONG_TR} ve oturum çerezini yeniler] --> B{{Belirteç süresi doldu mu, yoksa iptal mi edildi?}}\n"
        "  end\n"
        "  subgraph g2[Sunucu katmanı]\n"
        "    C[(PostgreSQL birincil veritabanı — oturumlar tablosu)]\n"
        "    D[[Kimlik doğrulama hizmeti /api/v2/auth/refresh]]\n"
        "    E>Denetim günlüğüne olay yazılır]\n"
        "  end\n"
        "  B -->|evet, yenileme belirteci geçerli| D\n"
        "  B -->|hayır| F([Kullanıcı giriş sayfasına yönlendirilir])\n"
        "  D --> C\n  D -.->|asenkron, en fazla 3 deneme| E\n"
        "  C ==> G{{Önbellek: Redis küme düğümü 3}}\n"
        "  G --> H[/Yanıt: 200 OK, yeni erişim belirteci/]\n"
        "  G --> I[\\Hata: 503 hizmet kullanılamıyor\\]\n"
        "  class D,H ok\n  class I,F bad",
    ),
    "flowchart-wide": (
        "",
        "flowchart LR\n"
        + "\n".join(
            f"  N{i}[Aşama {i}: veri doğrulama ve dönüştürme] --> N{i + 1}[Aşama {i + 1}: veri doğrulama ve dönüştürme]"
            for i in range(1, 11)
        ),
    ),
    "sequence": (
        "sequenceDiagram\n  İstemci->>Sunucu: istek\n  Sunucu-->>İstemci: yanıt",
        "sequenceDiagram\n  autonumber\n"
        "  participant U as Kullanıcı (mobil uygulama, iOS 18)\n"
        "  participant G as API ağ geçidi\n  participant A as Kimlik doğrulama hizmeti\n"
        "  participant D as Veritabanı (birincil)\n  participant Q as İleti kuyruğu\n"
        f"  U->>G: POST /api/v2/oturum — {LONG_TR}\n"
        "  G->>A: belirteci doğrula (JWT, RS256, 15 dakikalık süre)\n"
        "  alt belirteç geçerli\n    A->>D: SELECT * FROM oturumlar WHERE kimlik = $1\n"
        "    D-->>A: 1 satır\n    A-->>G: 200 OK\n  else belirteç süresi doldu\n"
        "    A-->>G: 401 Yetkisiz — yenileme belirteci gerekli\n  end\n"
        "  Note over G,Q: Denetim olayı kuyruğa asenkron yazılır, tüketici en fazla üç kez dener\n"
        "  loop her 30 saniyede bir\n    Q->>D: toplu yazma (en fazla 500 olay)\n  end\n"
        "  G-->>U: yanıt",
    ),
    "class": (
        "classDiagram\n  class Hayvan\n  Hayvan <|-- Köpek",
        "classDiagram\n"
        "  class OturumYöneticisi~T extends Kimlik~ {\n    +Map~String, List~Oturum~~ etkinOturumlar\n"
        "    -int azamiEşzamanlıOturumSayısı\n    +oturumAç(kullanıcıAdı: String, parola: SecureString) Sonuç~Oturum~\n"
        "    +oturumuKapat(oturumKimliği: UUID) void\n    #süresiDolanlarıTemizle()$ int\n  }\n"
        "  class Oturum {\n    +UUID kimlik\n    +Instant oluşturulmaZamanı\n    +Duration geçerlilikSüresi\n  }\n"
        "  class DenetimGünlüğü {\n    <<interface>>\n    +yaz(olay: Olay) void\n  }\n"
        '  OturumYöneticisi "1" *-- "0..*" Oturum : yönetir\n'
        "  OturumYöneticisi ..> DenetimGünlüğü : olayları bildirir\n"
        "  Oturum <|-- YöneticiOturumu\n  Oturum <|-- MisafirOturumu",
    ),
    "state": (
        "stateDiagram-v2\n  [*] --> Boşta\n  Boşta --> Meşgul",
        "stateDiagram-v2\n  [*] --> Taslak\n  Taslak --> İncelemede: yazar gönderdi (en az bir gözden geçiren atanmış)\n"
        "  state İncelemede {\n    [*] --> İlkOkuma\n    İlkOkuma --> DüzeltmeBekliyor: değişiklik istendi\n"
        "    DüzeltmeBekliyor --> İlkOkuma: yeni sürüm yüklendi\n    İlkOkuma --> Onaylandı\n  }\n"
        "  İncelemede --> Yayında: yayın penceresi açık\n  İncelemede --> Arşiv: 90 gün işlem görmedi\n"
        "  state fork_state <<fork>>\n  Yayında --> fork_state\n  fork_state --> Bildirim\n  fork_state --> Dizinleme\n"
        "  note right of Yayında\n    Yayındaki belge salt okunurdur;\n    düzeltme yeni bir taslak açar.\n  end note\n"
        "  Arşiv --> [*]",
    ),
    "er": (
        "erDiagram\n  MÜŞTERİ ||--o{ SİPARİŞ : verir",
        "erDiagram\n"
        '  MÜŞTERİ ||--o{ SİPARİŞ : "verir (en az bir adres zorunlu)"\n'
        '  SİPARİŞ ||--|{ SİPARİŞ_KALEMİ : içerir\n  ÜRÜN ||--o{ SİPARİŞ_KALEMİ : "birden fazla kalemde görünür"\n'
        '  MÜŞTERİ {\n    uuid kimlik PK\n    string adSoyad\n    string epostaAdresi UK "küçük harfe çevrilmiş"\n'
        "    timestamp kayıtTarihi\n  }\n"
        '  SİPARİŞ {\n    uuid kimlik PK\n    uuid müşteriKimliği FK\n    decimal toplamTutar "KDV dahil, TRY"\n  }\n'
        "  ÜRÜN {\n    string stokKodu PK\n    string açıklama\n  }",
    ),
    "journey": (
        "journey\n  title Bir gün\n  section Sabah\n    Uyan: 3: Ben",
        "journey\n  title Yeni kullanıcının ilk haftası — kayıttan ilk ödemeye kadar\n"
        "  section Kayıt\n    Tanıtım sayfasını okur: 4: Ziyaretçi\n"
        "    E-posta doğrulama bağlantısını bekler (spam klasörüne düştü): 1: Ziyaretçi, Destek\n"
        "  section İlk kullanım\n    Örnek projeyi açar: 5: Kullanıcı\n"
        "    İçe aktarma sihirbazında CSV kodlama hatası alır: 2: Kullanıcı\n"
        "  section Ödeme\n    Fiyatlandırma sayfasını karşılaştırır: 3: Kullanıcı, Satış\n    Kartla öder: 4: Kullanıcı",
    ),
    "gantt": (
        "gantt\n  title Plan\n  dateFormat YYYY-MM-DD\n  section Bir\n  Görev A :a1, 2026-01-01, 3d\n  Görev B :after a1, 4d",
        "gantt\n  title 2027 ilk çeyrek yol haritası — altyapı geçişi\n  dateFormat YYYY-MM-DD\n  axisFormat %d %b\n"
        "  excludes weekends\n  section Hazırlık\n"
        "  Mevcut veritabanı şemasının belgelenmesi ve envanter :done, a1, 2027-01-04, 6d\n"
        "  Yük testi ortamının kurulması :active, a2, after a1, 5d\n"
        "  section Geçiş\n  Okuma trafiğinin yüzde onunun yeni kümeye yönlendirilmesi :crit, b1, after a2, 4d\n"
        "  Yazma yolunun çift yazmaya alınması :b2, after b1, 8d\n  Tutarlılık denetimi :b3, after b2, 3d\n"
        "  section Kapanış\n  Eski kümenin salt okunur yapılması :milestone, c1, after b3, 0d\n"
        "  Belgelerin güncellenmesi ve devir teslim toplantısı :c2, after c1, 5d\n"
        "  Yedeklerin 90 gün saklanması :c3, after c1, 20d",
    ),
    "pie": (
        'pie title Pay\n  "a" : 3\n  "b" : 5',
        "pie showData\n  title Destek taleplerinin kategoriye göre dağılımı (son 30 gün)\n"
        + "\n".join(
            f'  "{n}" : {v}'
            for n, v in [
                ("Oturum açma ve parola sıfırlama sorunları", 412),
                ("Faturalandırma", 233),
                ("İçe aktarma hataları (CSV, kodlama)", 120),
                ("Mobil uygulama çökmesi", 64),
                ("Yavaşlık", 51),
                ("Diğer", 22),
                ("API sınırları", 9),
                ("Yerelleştirme", 4),
                ("Erişilebilirlik", 2),
                ("Güvenlik bildirimi", 1),
                ("Hesap silme", 1),
            ]
        ),
    ),
    "requirement": (
        "requirementDiagram\n  requirement r1 {\n    id: 1\n    text: çalışır\n    risk: high\n    verifymethod: test\n  }\n"
        "  element e1 {\n    type: simulation\n  }\n  e1 - satisfies -> r1",
        "requirementDiagram\n  requirement oturum_suresi {\n    id: GVN-12\n"
        "    text: Etkin olmayan oturum 15 dakika sonra kapatılmalı ve kullanıcı yeniden kimlik doğrulamalıdır\n"
        "    risk: high\n    verifymethod: test\n  }\n"
        "  functionalRequirement denetim {\n    id: GVN-13\n    text: Her oturum kapatma olayı denetim günlüğüne yazılır\n"
        "    risk: medium\n    verifymethod: inspection\n  }\n"
        "  element oturum_hizmeti {\n    type: hizmet\n    docref: depo/hizmetler/oturum\n  }\n"
        "  oturum_hizmeti - satisfies -> oturum_suresi\n  oturum_hizmeti - satisfies -> denetim\n  denetim - derives -> oturum_suresi",
    ),
    "gitgraph": (
        "gitGraph\n  commit\n  branch dev\n  commit\n  checkout main\n  merge dev",
        'gitGraph\n  commit id: "ilk kurulum"\n  commit id: "CI yapılandırması" tag: "v0.1.0"\n'
        '  branch geliştirme\n  commit id: "oturum yönetimi iskeleti"\n  branch özellik/kimlik-doğrulama-yenileme-belirteci\n'
        '  commit id: "JWT doğrulama"\n  commit id: "yenileme uç noktası"\n  checkout geliştirme\n'
        '  branch düzeltme/çerez-alanı\n  commit id: "SameSite=Lax"\n  checkout geliştirme\n'
        "  merge özellik/kimlik-doğrulama-yenileme-belirteci\n  merge düzeltme/çerez-alanı\n"
        '  checkout main\n  merge geliştirme tag: "v0.2.0-beta.1"\n  commit id: "sürüm notları" type: HIGHLIGHT\n'
        '  commit id: "geri alındı" type: REVERSE',
    ),
    "c4": (
        'C4Context\n  title Sistem\n  Person(a, "Kullanıcı", "okur")\n  System(b, "Kit", "çizer")\n  Rel(a, b, "kullanır")',
        "C4Context\n  title Belge yayın sistemi — bağlam\n"
        '  Person(yazar, "Teknik yazar", "Markdown sayfalarını yazar ve önizler")\n'
        '  Person(okur, "Okur", "Yayınlanan belgeleri telefondan ve masaüstünden okur")\n'
        '  System(kit, "Belge kiti", "Markdown kaynağını tek dosyalık HTML sayfalarına dönüştürür")\n'
        '  System_Ext(cdn, "İçerik dağıtım ağı", "Statik dosyaları önbellekten sunar")\n'
        '  SystemDb(arama, "Arama dizini", "Sayfa başlıkları ve gövde metni")\n'
        '  Rel(yazar, kit, "derler", "CLI")\n  Rel(kit, cdn, "yayınlar", "HTTPS")\n'
        '  Rel(okur, cdn, "okur", "HTTPS")\n  Rel(kit, arama, "dizinler")',
    ),
    "mindmap": (
        "mindmap\n  root((kit))\n    grafikler\n    tablolar",
        "mindmap\n  root((Belge kiti — yetenek haritası))\n"
        "    Grafikler\n      Kartezyen: çizgi, alan, dağılım, kabarcık\n      Dairesel: pasta, halka, radar, kutup alanı\n"
        "      Akış: sankey, kiriş, ağ\n      Dağılım: kutu, keman, yoğunluk, histogram\n"
        "    Diyagramlar\n      Akış şeması\n      Sıra diyagramı\n      Varlık ilişki\n"
        "    Tablolar\n      Süzme ve gruplama\n      Yapışkan başlık\n      Kopyalama: TSV ve GFM\n"
        "    Okuma deneyimi\n      Yazı boyutu ve sütun genişliği\n      Açık, koyu, sistem teması\n      Türkçe ve İngilizce arayüz",
    ),
    "timeline": (
        "timeline\n  title Tarihçe\n  2024 : başlangıç\n  2025 : büyüme",
        "timeline\n  title Ürünün beş yılı — önemli dönüm noktaları\n"
        "  section Kuruluş\n    2022 : İlk prototip : İki kişilik ekip : Kapalı beta, 40 kullanıcı\n"
        "    2023 : Tohum yatırımı : İlk ücretli müşteri (yerel bir muhasebe bürosu)\n"
        "  section Büyüme\n    2024 : Mobil uygulama yayında : Aylık etkin kullanıcı 12.000\n"
        "    2025 : Avrupa veri merkezi : KVKK ve GDPR uyumluluk denetimi tamamlandı\n"
        "  section Olgunluk\n    2026 : API platformu genel kullanıma açıldı : İş ortağı pazaryeri",
    ),
    "quadrant": (
        "quadrantChart\n  title Erişim\n  x-axis Düşük --> Yüksek\n  y-axis Düşük --> Yüksek\n"
        "  quadrant-1 A\n  quadrant-2 B\n  quadrant-3 C\n  quadrant-4 D\n  Nokta: [0.3, 0.6]",
        "quadrantChart\n  title Özellik önceliklendirme — etki ve çaba\n  x-axis Düşük çaba --> Yüksek çaba\n"
        "  y-axis Düşük etki --> Yüksek etki\n  quadrant-1 Planla\n  quadrant-2 Hemen yap\n  quadrant-3 Belki sonra\n"
        "  quadrant-4 Yapma\n"
        "  Tek tıkla oturum açma (SSO): [0.25, 0.85]\n  Karanlık tema: [0.15, 0.40]\n"
        "  Toplu içe aktarma sihirbazı: [0.70, 0.78]\n  Çevrimdışı mod: [0.88, 0.62]\n"
        "  Özel alan adları: [0.45, 0.30]\n  Gelişmiş arama süzgeçleri: [0.52, 0.55]\n"
        "  Denetim günlüğü dışa aktarma: [0.30, 0.20]\n  Yapay zekâ özetleri: [0.95, 0.95]\n  Sıfır noktası: [0.0, 0.0]",
    ),
    "sankey": (
        "sankey-beta\n\nA,B,10\nA,C,5",
        "sankey-beta\n\n"
        + "\n".join(
            [
                "Ziyaretçi,Kayıt formu,1200",
                "Ziyaretçi,Hemen çıkış,4300",
                "Kayıt formu,E-posta doğrulandı,900",
                "Kayıt formu,Formu yarıda bıraktı,300",
                "E-posta doğrulandı,İlk proje oluşturuldu,610",
                "E-posta doğrulandı,Etkin değil,290",
                "İlk proje oluşturuldu,Ücretsiz planda kaldı,480",
                "İlk proje oluşturuldu,Ücretli plana geçti,130",
            ]
        ),
    ),
    "xychart": (
        'xychart-beta\n  title "Satış"\n  x-axis [a, b, c]\n  y-axis "v" 0 --> 10\n  bar [1, 5, 9]',
        'xychart-beta\n  title "Aylık net nakit akışı (bin TRY) — negatif aylar dahil"\n'
        '  x-axis ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]\n'
        '  y-axis "Bin TRY" -1500 --> 2500\n  bar [-1200, -800, 300, 950, 1200, -400, 1800, 2100, 600, -300, 900, 2400]\n'
        "  line [-1000, -600, 200, 800, 1100, 100, 1500, 1900, 800, 100, 700, 2000]",
    ),
    "block": (
        "block-beta\n  columns 2\n  a b",
        'block-beta\n  columns 3\n  istemci["İstemci (tarayıcı, mobil)"]:3\n  space\n'
        '  ag["API ağ geçidi — hız sınırı, kimlik"] space\n'
        '  kimlik["Kimlik hizmeti"] sipariş["Sipariş hizmeti"] bildirim["Bildirim hizmeti (e-posta, SMS)"]\n'
        '  db[("PostgreSQL")]:3\n  istemci --> ag\n  ag --> kimlik\n  ag --> sipariş\n  sipariş --> db',
    ),
    "packet": (
        'packet-beta\n0-15: "Kaynak bağlantı noktası"\n16-31: "Hedef bağlantı noktası"',
        'packet-beta\n  title TCP başlığı\n0-15: "Kaynak bağlantı noktası"\n16-31: "Hedef bağlantı noktası"\n'
        '32-63: "Sıra numarası"\n64-95: "Onay numarası (ACK bayrağı ayarlıysa)"\n96-99: "Veri ofseti"\n'
        '100-105: "Ayrılmış"\n106: "URG"\n107: "ACK"\n108: "PSH"\n109: "RST"\n110: "SYN"\n111: "FIN"\n'
        '112-127: "Pencere boyutu"\n128-143: "Sağlama toplamı"\n144-159: "Acil işaretçisi"',
    ),
    "architecture": (
        "architecture-beta\n  group api(cloud)[API]\n  service db(database)[Veritabanı] in api\n"
        "  service server(server)[Sunucu] in api\n  db:L -- R:server",
        "architecture-beta\n  group bulut(cloud)[Üretim ortamı — Frankfurt bölgesi]\n"
        "  service ag(internet)[Genel ağ geçidi]\n  service web(server)[Web sunucusu kümesi] in bulut\n"
        "  service db(database)[Birincil veritabanı] in bulut\n  service disk(disk)[Nesne deposu — yedekler] in bulut\n"
        "  service kuyruk(server)[İleti kuyruğu] in bulut\n"
        "  ag:R -- L:web\n  web:R -- L:db\n  web:B -- T:kuyruk\n  db:B -- T:disk",
    ),
    "kanban": (
        "kanban\n  Yapılacak\n    t1[Görev bir]\n  Bitti\n    t2[Görev iki]",
        "kanban\n  Yapılacak\n    k1[Oturum süresi dolunca kullanıcıyı bilgilendiren uyarı]\n"
        "    k2[CSV içe aktarmada UTF-8 BOM desteği]\n  Sürüyor\n"
        "    k3[Mobil uygulamada karanlık tema; sistem ayarını izlemeli]@{ assigned: 'ayşe', priority: 'High' }\n"
        "  İncelemede\n    k4[Denetim günlüğü dışa aktarma]@{ ticket: GVN-13, priority: 'Very High' }\n"
        "  Bitti\n    k5[Parola sıfırlama e-postası şablonu]\n    k6[Hız sınırı: dakikada 600 istek]",
    ),
    "radar": (
        "radar-beta\n  axis a, b, c\n  curve x{1, 2, 3}",
        "radar-beta\n  title Çerçeve karşılaştırması\n"
        '  axis p["Performans"], g["Geliştirici deneyimi"], e["Ekosistem ve kütüphaneler"], o["Öğrenme eğrisi"], b["Bakım kolaylığı"], t["Tür güvenliği"]\n'
        '  curve a["Çerçeve A"]{4, 5, 3, 4, 4, 5}\n  curve b["Çerçeve B (eski sürüm)"]{3, 3, 5, 2, 3, 2}\n'
        "  max 5\n  min 0",
    ),
    "treemap": (
        'treemap-beta\n"Kök"\n    "a": 10\n    "b": 20',
        'treemap-beta\n"Bulut maliyetleri (aylık, USD)"\n    "Hesaplama"\n        "Web sunucuları": 4200\n'
        '        "Toplu iş kümeleri": 1800\n        "Geliştirme ortamları": 300\n    "Depolama"\n'
        '        "Nesne deposu": 900\n        "Yedekler (90 gün saklama)": 650\n    "Ağ"\n'
        '        "Veri çıkışı": 1100\n        "Yük dengeleyiciler": 120\n    "Gözlemlenebilirlik": 480',
    ),
}

# S3: more sections than the kit's ten plates and Mermaid's twelve colours.
MERMAID["timeline-many"] = (
    "",
    "timeline\n  title On iki dönem\n"
    + "".join(f"  section Dönem {i}\n    {2010 + i} : Olay {i} : Ayrıntı {i}\n" for i in range(1, 13)),
)
MERMAID["mindmap-many"] = (
    "",
    "mindmap\n  root((Kök))\n" + "".join(f"    Dal {i}\n      Yaprak {i}\n" for i in range(1, 13)),
)
