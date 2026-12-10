# El Kumandası

**Web kamerasıyla PDF sunumunu gez, slaytı işaretle ve üzerine çiz.**

Sunumda bir grafiği göstermek veya bir cümlenin altını çizmek için bilgisayarın başına dönmek gerekebiliyor. El Kumandası, kameranın gördüğü el hareketlerini slayt üzerindeki lazer ve çizim araçlarına dönüştürüyor. Görüntü İşleme dersi için geliştiriliyor.

## Neler yapabiliyor?

- Bir PNG veya JPG slayt açar. Denemek için hazır bir örnek slayt içerir.
- Çok sayfalı PDF sunumlarında el hareketiyle veya klavyeyle ileri ve geri gider. Sayfa numarasını ekranda gösterir.
- İşaret parmağının ucunu takip eder ve slaytın üzerinde yeşil bir nokta gösterir.
- Başparmak ve işaret parmağı birleştiğinde slayt üzerine çizer. Açık avuç bir saniye sabit tutulduğunda ekrandaki çizimleri temizler.
- Sunum açıkken her sayfanın çizimlerini ayrı tutar. Bir sayfaya geri dönünce çizimleri yeniden görünür.
- Küçük el hareketlerinden doğan titreşimi yumuşatır. El kaybolduğunda nokta gizlenir.
- Sağdaki kamera önizlemesinde, slaytın tamamına karşılık gelen kontrol alanını gösterir.

## Hızlı başlangıç

Mac'te Python 3.13 ve bir web kamerası kullan. Terminal'i proje klasöründe aç.

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python el_kumandasi.py
```

1. **Kamera izni ver.** macOS sorarsa Terminal'e izin ver.
2. **Slaytı işaretle.** Parmağını sağdaki kamera önizlemesinin yeşil çerçevesi içinde gezdir.
3. **Çizmek için parmaklarını birleştir.** Başparmakla işaret parmağını birleştirip elini hareket ettir. Parmaklarını ayırdığında çizgi ekranda kalır ve lazer moduna dönersin.
4. **Silmek için avucunu aç.** Avucunu kameraya dönük ve bir saniye sabit tut. Sağdaki çubuk dolunca o slayttaki çizimler temizlenir.
5. **PDF sayfasını değiştirmek için iki parmağını yatır.** İşaret ve orta parmağını yukarı doğru tut, yüzük ve serçe parmağını kapat. Sağda **İki parmak hazır** yazınca iki parmağını kamerada sağa yatırarak sonraki, sola yatırarak önceki sayfaya geç. Bir sonraki geçiş için parmaklarını dik konuma döndür. Klavyede sağ ve sol ok veya **D** ve **A** tuşları da kullanılabilir.
6. **Çıkmak için Esc'ye bas.**

Kurulumdan sonraki açılışlarda son komut yeterli. El takip modeli proje içinde gelir ve uygulama çevrimdışı çalışır.

### Kendi sunumunla dene

PowerPoint veya Keynote'tan sunumunu PDF olarak dışa aktar, ardından dosya yolunu ver. Terminal'e dosyayı sürükleyerek yolunu yazdırabilirsin.

```bash
.venv/bin/python el_kumandasi.py --pdf "$HOME/Downloads/Sunum.pdf"
```

PDF sayfalarını açmak için macOS'un PDFKit çerçevesi ve Xcode Command Line Tools kullanılır. Komut satırı araçları yüklü değilse `xcode-select --install` ile kurabilirsin.

Tek slayt için PNG veya JPG dosyası da açabilirsin.

```bash
.venv/bin/python el_kumandasi.py --slayt ~/Downloads/slayt.png
```

Harici kamera kullanıyorsan komutun sonuna `--kamera 1` ekleyebilirsin.

## Görüntü nasıl işleniyor?

```mermaid
flowchart LR
    A["Kamera karesi"] --> B["Aynalama ve boyutlandırma"]
    B --> C["21 el noktası"]
    C --> D["Konumu ve hareketi belirle"]
    D --> E["İşaretle, çiz, sil veya sayfa değiştir"]
```

| Araç | Projedeki görevi |
| --- | --- |
| OpenCV | Kamerayı okur, görüntüyü aynalar ve slayta işaretçiyi çizer. |
| MediaPipe Hand Landmarker | Elin 21 takip noktasını hazır modelle tahmin eder. Proje bu noktalardan 8 numaralı işaret parmağı ucunu kullanır. |
| NumPy | Parmak koordinatını slayt alanına uyarlar ve önceki konumla birleştirerek işaretçiyi yumuşatır. |

Çizim hareketi, başparmak ucu (4) ile işaret parmağı ucu (8) arasındaki mesafenin avuç boyutuna oranıyla algılanır. Bu oran, el kameraya yaklaşıp uzaklaştığında uygulamanın benzer şekilde tepki vermesini sağlar. Silme için dört parmağın açık olması ve avuç merkezinin bir saniye boyunca küçük bir alan içinde kalması gerekir.

Sayfa geçişinde işaret ve orta parmağının kökten uca açısı hesaplanır. İki parmak önce dik, sonra aynı yöne eğik konumda kısa süre tutulduğunda sayfa değişir. Tek hareketin birden fazla sayfayı atlamaması için yeni bir geçiş öncesinde dik konuma dönülür. PDFKit sayfaları gerektiğinde görüntüye dönüştürür. Çizimler sunum açık kaldığı sürece bellekte tutulur.

## Geliştirme planı

| Aşama | İçerik | Durum |
| --- | --- | --- |
| 1 | Kamera, el takibi ve tek slayt üzerinde lazer işaretçisi | Hazır |
| 2 | Parmakları birleştirerek slayta çizme ve çizgileri silme | Hazır |
| 3 | PDF sunumu, el hareketiyle sayfa geçişi ve sayfaya özel çizimler | Hazır |

## Örnek slayt

![Kamera görüntüsünden slayt işaretçisine uzanan üç adımı gösteren örnek slayt](assets/ornek-slayt.png)
