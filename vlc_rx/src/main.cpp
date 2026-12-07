// 接收端（Arduino Uno）「先放電再量」版
// 接線：偵測 LED 長腳 -> A0，短腳 -> GND（不接電阻）
//
// 原理：LED 被光照到會慢慢「充電」，但光熄了不會自己放電，讀值只會一直往上爬。
// 所以每個位元開始時，先把 A0 短暫接地（放電），再讓它累積一段時間後讀值：
// 這段時間有光 -> 讀值高；沒光 -> 讀值接近 0。每個位元互不影響。
#include <Arduino.h>

const int RX_PIN = A0;
const unsigned long BIT_US = 100000;      // 每個位元 100 ms，必須和發射端一樣
const unsigned long GUARD_US = 25000;     // 每個位元頭尾各留 25 ms 不量（容許時間誤差）
const unsigned long IDLE_WIN_US = 20000;  // 等待時每 20 ms 量一次，看有沒有起始位元
const int DETECT_DELTA = 20;              // 比暗的累積值高多少算「有光」
const int MIN_SIGNAL = 50;                // 起始位元至少要比暗高這麼多，才算真的訊號

int idleDark;   // 暗的時候，累積 20 ms 的讀值
int bitDark;    // 暗的時候，累積一個位元窗的讀值

void waitUntil(unsigned long t0, unsigned long dt) {
  while (micros() - t0 < dt);
}

void discharge() {                        // 把 LED 裡累積的電荷放掉
  pinMode(RX_PIN, OUTPUT);
  digitalWrite(RX_PIN, LOW);
  delayMicroseconds(200);
  pinMode(RX_PIN, INPUT);
}

int integrate(unsigned long us) {         // 放電後累積 us 微秒再讀
  discharge();
  unsigned long t = micros();
  waitUntil(t, us);
  return analogRead(RX_PIN);
}

int integrateWindow(unsigned long t0, unsigned long from, unsigned long to) {
  waitUntil(t0, from);
  discharge();
  waitUntil(t0, to);
  return analogRead(RX_PIN);
}

void setup() {
  Serial.begin(115200);
  long s = 0;
  for (int i = 0; i < 10; i++) s += integrate(IDLE_WIN_US);
  idleDark = s / 10;
  s = 0;
  for (int i = 0; i < 5; i++) s += integrate(BIT_US - 2 * GUARD_US);
  bitDark = s / 5;
  Serial.print("# idleDark="); Serial.print(idleDark);
  Serial.print(" bitDark="); Serial.println(bitDark);
}

void loop() {
  int v = integrate(IDLE_WIN_US);
  if (v <= idleDark + DETECT_DELTA) return;     // 還沒有光

  unsigned long t0 = micros() - IDLE_WIN_US;    // 起始位元大約從這 20 ms 開始
  int vals[10];                                 // 起始位元、8 個資料位元、停止位元
  for (int k = 0; k < 10; k++) {
    vals[k] = integrateWindow(t0, k * BIT_US + GUARD_US, (k + 1) * BIT_US - GUARD_US);
  }

  int thresh = (bitDark + vals[0]) / 2;         // 起始位元（亮）和暗的中點

  // 起始位元太弱，或停止位元還是亮的 -> 不是真的訊號，丟掉
  if (vals[0] < bitDark + MIN_SIGNAL || vals[9] > thresh) {
    Serial.print("# ignored noise, start="); Serial.println(vals[0]);
    discharge();
    return;
  }

  char bits[9];
  for (int i = 0; i < 8; i++) bits[i] = vals[i + 1] > thresh ? '1' : '0';
  bits[8] = 0;

  Serial.print("# thresh="); Serial.print(thresh);
  Serial.print(" | start/8bits/stop:");
  for (int k = 0; k < 10; k++) { Serial.print(' '); Serial.print(vals[k]); }
  Serial.println();
  if (vals[9] > thresh) Serial.println("# warning: stop bit bright");
  Serial.println(bits);
  discharge();
}
