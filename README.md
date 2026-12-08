# El Kumandası

**Web kamerasıyla slaytı işaretle, üzerine çiz ve çizimlerini temizle.**

Sunumda bir grafiği göstermek veya bir cümlenin altını çizmek için bilgisayarın başına dönmek gerekebiliyor. El Kumandası, kameranın gördüğü el hareketlerini slayt üzerindeki lazer ve çizim araçlarına dönüştürüyor. Görüntü İşleme dersi için geliştiriliyor.

## Neler yapabiliyor?

- Bir PNG veya JPG slayt açar. Denemek için hazır bir örnek slayt içerir.
- İşaret parmağının ucunu takip eder ve slaytın üzerinde yeşil bir nokta gösterir.
- Başparmak ve işaret parmağı birleştiğinde slayt üzerine çizer. Açık avuç bir saniye sabit tutulduğunda ekrandaki çizimleri temizler.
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
5. **Çıkmak için Esc'ye bas.**

Kurulumdan sonraki açılışlarda son komut yeterli. El takip modeli proje içinde gelir ve uygulama çevrimdışı çalışır.

### Kendi slaydınla dene

Sunumundan bir slaytı PNG veya JPG olarak dışa aktar ve dosya yolunu ver.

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
    D --> E["İşaretle, çiz veya sil"]
```

| Araç | Projedeki görevi |
| --- | --- |
| OpenCV | Kamerayı okur, görüntüyü aynalar ve slayta işaretçiyi çizer. |
| MediaPipe Hand Landmarker | Elin 21 takip noktasını hazır modelle tahmin eder. Proje bu noktalardan 8 numaralı işaret parmağı ucunu kullanır. |
| NumPy | Parmak koordinatını slayt alanına uyarlar ve önceki konumla birleştirerek işaretçiyi yumuşatır. |

Çizim hareketi, başparmak ucu (4) ile işaret parmağı ucu (8) arasındaki mesafenin avuç boyutuna oranıyla algılanır. Bu oran, el kameraya yaklaşıp uzaklaştığında uygulamanın benzer şekilde tepki vermesini sağlar. Silme için dört parmağın açık olması ve avuç merkezinin bir saniye boyunca küçük bir alan içinde kalması gerekir.

## Geliştirme planı

| Aşama | İçerik | Durum |
| --- | --- | --- |
| 1 | Kamera, el takibi ve tek slayt üzerinde lazer işaretçisi | Hazır |
| 2 | Parmakları birleştirerek slayta çizme ve çizgileri silme | Hazır |
| 3 | El hareketiyle slayt geçişi ve istemeden yapılan geçişleri önleme | Planlandı |

## Örnek slayt

![Kamera görüntüsünden slayt işaretçisine uzanan üç adımı gösteren örnek slayt](assets/ornek-slayt.png)
