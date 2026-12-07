# 打字 -> 加密 + CRC + Hamming 編碼 -> 存進 ESP32；按 ESP32 的按鈕就會用 LED 發送
# 需要：pip install pyserial，並且 vlc_codec.py 要放在同一個資料夾
import time
import serial

from vlc_codec import build_frame

TX_PORT = "COM7"      # ESP32 的序列埠


def open_port(port):
    ser = serial.Serial()
    ser.port = port
    ser.baudrate = 115200
    ser.timeout = 1
    ser.dtr = False   # 避免打開序列埠時把 ESP32 重開或拉進燒錄模式
    ser.rts = False
    ser.open()
    time.sleep(1)
    ser.reset_input_buffer()
    return ser


if __name__ == "__main__":
    ser = open_port(TX_PORT)
    try:
        while True:
            text = input("\n輸入要傳的文字（直接按 Enter 結束）：")
            if not text:
                break
            try:
                tx = build_frame(text)
            except ValueError as e:
                print(e)
                continue

            n_plain = len(text.encode("utf-8"))
            print(f"原文 {n_plain} 個位元組 -> 編碼後 {len(tx)} 個位元組"
                  f"（約 {len(tx) * 1.1:.0f} 秒傳完）")

            ser.reset_input_buffer()
            ser.write(("MSG:" + tx.hex() + "\n").encode())
            deadline = time.time() + 300
            while time.time() < deadline:
                resp = ser.readline().decode(errors="ignore").strip()
                if resp.startswith("SAVED"):
                    print("ESP32 已存好。按一下按鈕就會用 LED 發送。可以關掉這個程式了。")
                    break
                if resp.startswith("ERR"):
                    print("ESP32 回報錯誤：", resp)
                    break
            else:
                print("等太久沒有回應，確認 TX_PORT 和 ESP32 程式是否正確")
    finally:
        ser.close()
