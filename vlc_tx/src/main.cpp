// 發射端（ESP32-S3-CAM）按鈕版
// - 用 send_text.py 打字 -> 訊息（已加密）存進 ESP32 的快閃記憶體
// - 平常 LED 不亮；按一下按鈕，才把訊息用 LED 發送一次
// - 重新開機後也還記得上一則訊息，所以之後可以不接電腦、插行動電源使用
// 按鈕模組接線：VCC -> 3V3（不要接 5V），GND -> GND，OUT -> G47
#include <Arduino.h>
#include <Preferences.h>

const int TX_PIN = 21;                  // LED 接在 G21（經 470Ω）
const int BUTTON_PIN = 47;              // 按鈕模組 OUT 接 G47
const unsigned long BIT_US = 100000;    // 每個位元 100 ms，必須和接收端一樣
const size_t MAX_LEN = 200;             // 訊息最多 200 個位元組

Preferences prefs;
uint8_t msg[MAX_LEN];
size_t msgLen = 0;
String inLine;
int btnIdle;                            // 沒按時按鈕腳的電位（開機時自動量，高低都能用）

void waitNext(unsigned long &t, unsigned long dt) {
  t += dt;
  while ((long)(micros() - t) < 0);
}

void sendByte(uint8_t b) {
  unsigned long t = micros();
  digitalWrite(TX_PIN, HIGH);                     // 起始位元
  waitNext(t, BIT_US);
  for (int i = 7; i >= 0; i--) {                  // 8 個資料位元，高位先送
    digitalWrite(TX_PIN, (b >> i) & 1 ? HIGH : LOW);
    waitNext(t, BIT_US);
  }
  digitalWrite(TX_PIN, LOW);                      // 停止位元
  waitNext(t, 2 * BIT_US);
}

void loadMsg() {
  prefs.begin("vlc", true);
  msgLen = prefs.getBytesLength("msg");
  if (msgLen > MAX_LEN) msgLen = 0;
  if (msgLen) prefs.getBytes("msg", msg, msgLen);
  prefs.end();
}

void saveMsg() {
  prefs.begin("vlc", false);
  prefs.putBytes("msg", msg, msgLen);
  prefs.end();
}

int hexVal(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

// 電腦送來的格式：MSG:十六進位字串，例如 MSG:1e090f5e5f38
void handleLine(String s) {
  s.trim();
  if (!s.startsWith("MSG:")) return;
  String h = s.substring(4);
  size_t n = h.length() / 2;
  if (n == 0 || n > MAX_LEN || h.length() % 2) { Serial.println("ERR length"); return; }
  uint8_t tmp[MAX_LEN];
  for (size_t i = 0; i < n; i++) {
    int hi = hexVal(h[2 * i]), lo = hexVal(h[2 * i + 1]);
    if (hi < 0 || lo < 0) { Serial.println("ERR hex"); return; }
    tmp[i] = hi * 16 + lo;
  }
  memcpy(msg, tmp, n);
  msgLen = n;
  saveMsg();
  Serial.print("SAVED "); Serial.println(n);
}

void pollSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') { handleLine(inLine); inLine = ""; }
    else if (inLine.length() < 600) inLine += c;
  }
}

bool buttonPressed() {                            // 電位和「沒按」不同 = 按下
  if (digitalRead(BUTTON_PIN) == btnIdle) return false;
  delay(30);                                      // 去彈跳
  return digitalRead(BUTTON_PIN) != btnIdle;
}

void setup() {
  pinMode(TX_PIN, OUTPUT);
  digitalWrite(TX_PIN, LOW);
  pinMode(BUTTON_PIN, INPUT);           // 按鈕模組本身有電阻，不用內建上拉
  Serial.setRxBufferSize(1024);
  Serial.begin(115200);
  delay(100);
  btnIdle = digitalRead(BUTTON_PIN);    // 開機時不要按著按鈕
  loadMsg();
}

void loop() {
  pollSerial();

  if (buttonPressed()) {
    if (msgLen == 0) {
      Serial.println("NO MESSAGE");
    } else {
      Serial.println("SENDING");
      for (size_t i = 0; i < msgLen; i++) sendByte(msg[i]);
      Serial.println("SENT");
    }
    while (digitalRead(BUTTON_PIN) != btnIdle) delay(10);   // 等放開，避免按一次發好幾次
  }
  delay(10);
}
