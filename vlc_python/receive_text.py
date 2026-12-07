# 接收：Arduino 送來的 0/1 -> Hamming 修正 -> CRC 檢查 -> 解密 -> 文字
# 需要：pip install pyserial，並且 vlc_codec.py 要放在同一個資料夾
import time
import serial

from vlc_codec import FrameDecoder

RX_PORT = "COM6"      # Arduino 的序列埠
GAP_S = 2.5           # 超過這麼久沒收到位元組，就當成新的一則訊息開始
SHOW_DETAIL = True    # 是否顯示每個位元組的解碼細節

ser = serial.Serial(RX_PORT, 115200, timeout=1)
print("等待訊號中…（Ctrl+C 結束）")

dec = FrameDecoder()
last = time.time()
STATUS = {"ok": "正確", "fixed": "已修正 1 位元", "bad": "錯太多，無法修正"}

try:
    while True:
        line = ser.readline().decode(errors="ignore").strip()
        if not line:
            continue
        if line.startswith("#"):                  # Arduino 的診斷訊息
            if SHOW_DETAIL:
                print(line)
            continue
        if len(line) != 8 or set(line) - {"0", "1"}:
            continue

        now = time.time()
        if now - last > GAP_S and dec.waiting():
            print("（上一則訊息沒收完，捨棄）")
            dec.reset()
        last = now

        nibble, status, result = dec.feed(int(line, 2))
        if SHOW_DETAIL or status != "ok":
            print(f"{line}  ->  資料 {nibble:04b}  {STATUS[status]}")

        if result:
            print("-" * 40)
            print("收到文字：", result["text"])
            print(f"修正了 {result['fixed']} 個位元，"
                  f"無法修正 {result['bad']} 組，"
                  f"CRC 檢查：{'通過' if result['crc_ok'] else '失敗（內容可能有錯）'}")
            print("-" * 40)
except KeyboardInterrupt:
    ser.close()
