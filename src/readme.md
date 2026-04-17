SGK İŞVEREN SİSTEMİ - MÜFREDAT OTOMASYON REHBERİ

🎯 1. GENEL MANTIK VE AKIŞ

Bu otomasyon, bir hesaba tek bir kez giriş yaptıktan sonra aynı oturum (session) içerisinde sırasıyla iki farklı PDF dosyasını indirecek şekilde tasarlanmıştır.

Oturum Açma: Kullanıcı adı ve şifrelerle sisteme girilir.

Pop-up Geçişi: SGK, sistemi yeni bir pencerede (Pop-up) açar. Botun odağı derhal bu yeni sekmeye (window_handles[-1]) aktarılır.

Menü Yönlendirmesi: Sol menüden İŞVEREN sekmesi açılır ve altından MÜFREDAT KARTI linkine tıklanarak asıl operasyon ekranına varılır.

Aşama 1: 6661 Asgari Destek PDF'si indirilir.

Aşama 2: Sayfa yenilenmeden / çıkış yapılmadan aynı ekranda seçimler değiştirilip Müfredat PDF'si indirilir.

🗓️ 2. TARİH HESAPLAMA MANTIĞI (KRİTİK)

Tarih seçimi sadece Aşama 2 (Müfredat) için yapılacaktır. Aşama 1'de (Asgari Destek) yıl otomatik olarak geldiği için tarihe dokunulmaz.

Matematik Kuralı: Frontend'den gelen periyot değerinin tam 1 ay gerisine gidilecektir. Bulunan bu "1 ay önceki" tarih, hem Başlangıç hem de Bitiş kutusuna (iki kutuya da aynı olacak şekilde) girilecektir.

Örnek 1 (Normal Ay): * Frontend'den Gelen: 2026-04

Botun Hesapladığı: 2026-03

Botun İki Kutuya Gireceği Değer: 2026/03 (Sitenin dropdown formatı)

Örnek 2 (Yıl Dönümü): * Frontend'den Gelen: 2026-01

Botun Hesapladığı: 2025-12

Botun İki Kutuya Gireceği Değer: 2025/12

🚀 3. ADIM ADIM İŞLEM SENARYOSU

🟢 AŞAMA 0: Menüye Ulaşım

Bot yeni açılan pop-up pencereye geçiş yapar ve ekranı tam ekran (maximize) yapar.

Sol Menüde İŞVEREN yazan linke tıklanır. (XPATH ile bulunacak)

Açılan alt menüden MÜFREDAT KARTI linkine tıklanır. (ID: menuForm:anaMenu1subItem0)

Ekranın yüklenmesi beklenir (1-2 saniye).

🔵 AŞAMA 1: 6661 Asgari Destek İndirme

Seçim Kutusu (secim) bulunur ve değeri 3 (6661 Asgari Destek) olarak değiştirilir. (Yıl otomatik gelir, dokunma).

Listele butonuna (secimBelirle_0) tıklanır. Arkada tablonun yüklenmesi için kısa bir süre (time.sleep) beklenir.

Sayfanın altında beliren Pdf Döküm Al butonuna (asgariDestekHazirlaPdfOlustur_0) basılarak ilk belge indirilir.

🟣 AŞAMA 2: Müfredat PDF İndirme (Aynı Sayfada)

Seçim Kutusu (secim) tekrar bulunur ve bu sefer değeri 1 (Müfredat) olarak değiştirilir. Sayfa dinamik olarak kendini günceller.

Borç Türü (secimBelirle_borcTur) kontrol edilir. Zaten varsayılan olarak 100 (HEPSİ) seçilidir, müdahale edilmez.

Seçim Şekli (muf_secim) kutusu bulunur ve değeri 1 (Dönem) olarak değiştirilir. Ekrandaki tarih kutuları Dönem formatına göre güncellenir.

Tarih Girişi: * Hesaplanan 1 ay önceki tarih değeri (örn. 2026/03), beliren Dönem Aralığı dropdown/input alanlarına (hem başlangıç hem bitiş kutusuna) seçtirilir/yazdırılır.

Listele butonuna (secimBelirle_0) basılır. Tablonun yüklenmesi beklenir.

Aşağıda beliren yeni ve farklı PDF Döküm Al butonuna (secimBelirle_mufredatKartiPdf) basılarak ikinci belge de indirilir.

🛠️ 4. ELEMENT KİMLİK KARTI (SÖZLÜK)

Sayfadaki hiçbir öğeyi şansa bırakmıyoruz. Tüm elementlerin kesin konumları:

Eleman AdıKullanım AmacıHTML ID / SeçiciDeğer (Value) / Formatİşveren MenüsüSol menüyü açarXPATH: //a[contains(text(), 'İŞVEREN')]Tıklama (click())Müfredat Kartı LinkiAna işlem sayfasına giderID: menuForm:anaMenu1subItem0Tıklama (click())Ana Seçim Kutusuİşlem türünü belirlerID: secim3 = Asgari Destek



1 = Müfredat

Borç TürüBorç türünü belirlerID: secimBelirle_borcTur100 = HEPSİSeçim ŞekliTarih formatını belirlerID: muf_secim1 = DönemListele ButonuVerileri ekrana getirirID: secimBelirle_0Tıklama (click())Asgari Destek PDFİlk aşamanın PDF indirme butonuID: asgariDestekHazirlaPdfOlustur_0Tıklama (click())Müfredat PDFİkinci aşamanın PDF indirme butonuID: secimBelirle_mufredatKartiPdfTıklama (click())