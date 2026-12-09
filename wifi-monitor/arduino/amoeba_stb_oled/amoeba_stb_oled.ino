#include "amoeba_config.h"
#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include <WiFiClient.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <math.h>

#define OLED_WIDTH 128
#define OLED_HEIGHT 64
#define OLED_ADDR 0x3C
#define OLED_SDA D2
#define OLED_SCL D1
#define BUTTON_PIN D5
#define REFRESH_MS 2000UL
#define PAGE_MS 30000UL
#define BUTTON_DEBOUNCE_MS 35UL
#define WIFI_RETRY_MS 10000UL
#define HTTP_TIMEOUT_MS 2500
#define STALE_AFTER_MS 10000UL

Adafruit_SSD1306 display(OLED_WIDTH, OLED_HEIGHT, &Wire, -1);
unsigned long lastFetch = 0, lastPage = 0, lastWifiRetry = 0, lastSuccess = 0, lastDebounce = 0;
uint8_t page = 0;
bool apiOnline = false, lastButtonReading = HIGH, stableButtonState = HIGH;
float cpu = 0, ram = 0, tempC = NAN, rx = 0, tx = 0;
String hostIp = "--", uptimeText = "--", interfaceName = "--";

void header(const char* label) {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);
  display.setCursor(0, 0);
  display.print("AMOEBA  ");
  display.print(label);
  display.drawLine(0, 10, 127, 10, SSD1306_WHITE);
}

void centerText(const String& value, int y, uint8_t size) {
  display.setTextSize(size);
  int16_t x1, y1;
  uint16_t width, height;
  display.getTextBounds(value, 0, y, &x1, &y1, &width, &height);
  display.setCursor(max(0, (128 - (int)width) / 2), y);
  display.print(value);
}

String formatUptime(unsigned long seconds) {
  unsigned long days = seconds / 86400;
  seconds %= 86400;
  unsigned long hours = seconds / 3600;
  seconds %= 3600;
  return String(days) + "d " + String(hours) + "h " + String(seconds / 60) + "m";
}

void fetchStatus() {
  if (WiFi.status() != WL_CONNECTED) { apiOnline = false; return; }
  WiFiClient client;
  HTTPClient http;
  http.setTimeout(HTTP_TIMEOUT_MS);
  if (!http.begin(client, AMOEBA_API_URL)) { apiOnline = false; return; }

  const int code = http.GET();
  bool parsed = false;
  if (code == HTTP_CODE_OK) {
    StaticJsonDocument<2048> doc;
    if (!deserializeJson(doc, http.getStream())) {
      cpu = doc["cpu_percent"] | 0.0;
      ram = doc["memory"]["percent"] | 0.0;
      tempC = doc["temperature_c"].isNull() ? NAN : doc["temperature_c"].as<float>();
      hostIp = String((const char*)(doc["ip"] | "--"));
      uptimeText = formatUptime(doc["uptime_seconds"] | 0UL);
      const char* selectedInterface = doc["primary_interface"] | "";
      JsonVariantConst selectedLink = doc["network"][selectedInterface];
      if (selectedLink.isNull()) {
        selectedInterface = doc["network"]["eth1"].isNull() ? "eth0" : "eth1";
        selectedLink = doc["network"][selectedInterface];
      }
      interfaceName = selectedLink.isNull() ? "--" : selectedInterface;
      rx = selectedLink["rx_mbps"] | 0.0;
      tx = selectedLink["tx_mbps"] | 0.0;
      parsed = true;
    }
  }
  http.end();
  apiOnline = parsed;
  if (parsed) lastSuccess = millis();
}

void drawSystem() {
  header("SYSTEM");
  display.setTextSize(1);
  display.setCursor(0, 17); display.printf("CPU  %4.1f%%", cpu);
  display.setCursor(0, 31); display.printf("RAM  %4.1f%%", ram);
  display.setCursor(0, 45); display.print("TEMP ");
  if (isnan(tempC)) display.print("--");
  else { display.print(tempC, 1); display.print(" C"); }
  display.display();
}

void drawNetwork() {
  header("NETWORK");
  display.setTextSize(1);
  display.setCursor(0, 15); display.print("IF   "); display.print(interfaceName);
  display.setCursor(0, 27); display.print("IP   "); display.print(hostIp);
  display.setCursor(0, 39); display.printf("UP   %6.2f Mbps", tx);
  display.setCursor(0, 51); display.printf("DOWN %6.2f Mbps", rx);
  display.display();
}

void drawStatus() {
  header("STATUS");
  display.setTextSize(1);
  display.setCursor(0, 16); display.print(apiOnline ? "API: ONLINE" : "API: OFFLINE");
  display.setCursor(0, 29); display.print(WiFi.status() == WL_CONNECTED ? "WiFi: CONNECTED" : "WiFi: LOST");
  display.setCursor(0, 42); display.print("Uptime: "); display.print(uptimeText);
  display.setCursor(0, 55); display.print("Node IP: "); display.print(WiFi.localIP());
  display.display();
}

void drawDisplay() {
  if (!apiOnline) {
    header("CONNECTION");
    display.setCursor(0, 19); display.print(WiFi.status() == WL_CONNECTED ? "API unavailable" : "Joining WiFi...");
    display.setCursor(0, 33); display.print("Retrying automatically");
    display.setCursor(0, 47); display.print("Button: next page");
    if (lastSuccess && millis() - lastSuccess > STALE_AFTER_MS) {
      display.setCursor(0, 57); display.print("Data is stale");
    }
    display.display();
    return;
  }
  switch (page) {
    case 0: drawSystem(); break;
    case 1: drawNetwork(); break;
    default: drawStatus(); break;
  }
}

void handleButton(unsigned long now) {
  const bool reading = digitalRead(BUTTON_PIN);
  if (reading != lastButtonReading) {
    lastDebounce = now;
    lastButtonReading = reading;
  }
  if (now - lastDebounce >= BUTTON_DEBOUNCE_MS && reading != stableButtonState) {
    stableButtonState = reading;
    if (stableButtonState == LOW) {
      page = (page + 1) % 3;
      lastPage = now;
      drawDisplay();
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  Wire.begin(OLED_SDA, OLED_SCL);
  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) {
    Serial.println(F("SSD1306 init failed. Check wiring and I2C address."));
    while (true) delay(1000);
  }
  display.clearDisplay();
  centerText("AMOEBA", 20, 2);
  centerText("STB MONITOR", 42, 1);
  display.display();

  WiFi.mode(WIFI_STA);
  WiFi.persistent(false);
  WiFi.setAutoReconnect(true);
  WiFi.setSleepMode(WIFI_NONE_SLEEP);
  WiFi.begin(AMOEBA_WIFI_SSID, AMOEBA_WIFI_PASSWORD);
  lastFetch = millis() - REFRESH_MS;
  lastPage = millis();
}

void loop() {
  const unsigned long now = millis();
  handleButton(now);
  if (WiFi.status() != WL_CONNECTED && now - lastWifiRetry >= WIFI_RETRY_MS) {
    lastWifiRetry = now;
    WiFi.reconnect();
  }
  if (now - lastFetch >= REFRESH_MS) {
    lastFetch = now;
    fetchStatus();
    drawDisplay();
  }
  if (now - lastPage >= PAGE_MS) {
    lastPage = now;
    page = (page + 1) % 3;
    drawDisplay();
  }
  delay(10);
}
