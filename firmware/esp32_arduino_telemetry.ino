/*
 * WebSerial Scope - ESP32 / Arduino Örnek Telemetri Firmware
 * USB Seri Port (115200 baud) üzerinden ch1, ch2 kanallarını gönderir.
 * Komutlar:
 *   RATE <ms>  -> örnekleme periyodunu değiştirir (ör. RATE 20)
 *   LED ON/OFF -> dahili LED'i açar/kapatır
 */

const int PIN_ADC1 = 34; // Arduino Uno için A0 kullanın
const int PIN_ADC2 = 35; // Arduino Uno için A1 kullanın
const int PIN_LED  = 2;  // Arduino Uno için LED_BUILTIN (13)

unsigned long sampleIntervalMs = 20;
unsigned long lastSampleMs = 0;

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED, OUTPUT);
  delay(200);
  Serial.println("# WebSerial Scope Hazir (Komutlar: RATE 20, LED ON, LED OFF)");
}

void handleCommand(String cmd) {
  cmd.trim();
  cmd.toUpperCase();
  if (cmd == "LED ON") {
    digitalWrite(PIN_LED, HIGH);
    Serial.println("# LED=ON");
  } else if (cmd == "LED OFF") {
    digitalWrite(PIN_LED, LOW);
    Serial.println("# LED=OFF");
  } else if (cmd.startsWith("RATE ")) {
    long val = cmd.substring(5).toInt();
    if (val >= 5 && val <= 2000) {
      sampleIntervalMs = (unsigned long)val;
      Serial.print("# RATE_MS=");
      Serial.println(sampleIntervalMs);
    }
  }
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    handleCommand(cmd);
  }

  unsigned long now = millis();
  if (now - lastSampleMs >= sampleIntervalMs) {
    lastSampleMs = now;
    // 12-bit ESP32 ADC (0-4095 -> 0-3.3V); Arduino Uno'da 1023.0 ve 5.0V kullanabilirsiniz
    float v1 = analogRead(PIN_ADC1) * (3.3f / 4095.0f);
    float v2 = analogRead(PIN_ADC2) * (3.3f / 4095.0f);

    Serial.print("t=");
    Serial.print(now);
    Serial.print(",ch1=");
    Serial.print(v1, 3);
    Serial.print(",ch2=");
    Serial.println(v2, 3);
  }
}
