# 📡 WebSerial Scope — ESP32 / Arduino Canlı Osiloskop ve Telemetri Paneli

ESP32, Arduino veya STM32 mikrodenetleyicilerinden USB Seri Port (UART) üzerinden gelen verileri **Chrome/Edge Web Serial API** ile canlı grafik olarak izleyen, **Python 3.12** arka ucu ile çoklu format ayrıştırma, RMS/Vpp/frekans analizi, CSV dışa aktarma ve donanımsız simülasyon sunan açık kaynaklı araç.

## Özellikler
- **Çoklu Telemetri Ayrıştırıcı:** `t=125,ch1=2.45,ch2=1.10`, JSON (`{"t":50,"ch1":3.1}`) veya CSV satırlarını otomatik algılar.
- **Canlı Osiloskop & İstatistikler:** Vpp, RMS, AC-RMS, Min/Max ve sıfır/ortalama geçişiyle frekans tahmini.
- **Donanımsız Demo Modu:** Sinüs, kare/PWM, üçgen, karma harmonik ve sönümlü RLC salınım dalgaları üretip test etme.
- **Hazır Firmware:** `firmware/esp32_arduino_telemetry.ino` ile 115200 baud iki kanallı ADC + seri komut (`RATE <ms>`, `LED ON/OFF`) desteği.

## Kurulum & Çalıştırma
```bash
git clone https://github.com/Yahyaemreunal/webserial-scope.git
cd webserial-scope
python app.py
```
Windows üzerinde `Baslat.bat` ile doğrudan başlatabilirsiniz (`http://127.0.0.1:8132`).

## Testler
```bash
python -m unittest discover -s tests -v
```
