# El Kumandası

Bilgisayarın yanına dönmeden sunumda bir noktayı göstermek için kullanılan kamera tabanlı işaretçi. Parmağını kamerada hareket ettirdiğinde lazer noktası slaytın üzerinde ilerler.

## Çalıştırma

Python 3.13 ile ilk kurulumu proje klasöründe yap.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Ortam hazırsa doğrudan aç.

```sh
.venv/bin/python el_kumandasi.py
```

Örnek slayt otomatik yüklenir. PowerPoint veya Keynote'tan PNG ya da JPG olarak dışa aktardığın tek bir slaytı da açabilirsin.

```sh
.venv/bin/python el_kumandasi.py --slayt ~/Downloads/slayt.png
```

Terminal'e kamera izni ver. Sağdaki kamera görüntüsünde işaret parmağının ucunu yeşil çerçevenin içinde gezdir. Harici webcam seçmek için komuta `--kamera 1` ekleyebilirsin. **Esc** ile çık.

## Görüntü işleme

OpenCV kamera görüntüsünü aynalar. MediaPipe elin 21 noktasını çıkarır. İşaret parmağının ucuna karşılık gelen 8 numaralı nokta, kameradaki kontrol çerçevesinden slaytın koordinatlarına aktarılır. Küçük titreşimler ardışık konumlar yumuşatılarak azaltılır. El kadraj dışına çıkınca işaretçi kaybolur. Model dosyası projeye dahildir ve kurulumdan sonra çevrimdışı çalışır.
