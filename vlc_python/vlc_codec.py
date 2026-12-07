# 共用的編碼工具：加密、CRC 檢查碼、Hamming 錯誤修正
#
# 一則訊息的處理順序（發送端）：
#   文字 -> UTF-8 位元組 -> XOR 加密 -> 加上「長度」和「CRC」 -> 每個位元組拆成兩半，
#   每半（4 位元）用 Hamming 編成 8 位元 -> 用 LED 發送
# 接收端反過來：Hamming 修正 -> 組回位元組 -> CRC 檢查 -> 解密 -> 文字

KEY = b"vlc2026"      # 金鑰，發送端和接收端必須一樣


def xor_crypt(data: bytes) -> bytes:
    """XOR 加密；再做一次同樣的運算就是解密"""
    return bytes(b ^ KEY[i % len(KEY)] for i, b in enumerate(data))


def crc8(data: bytes) -> int:
    """CRC-8（多項式 0x07）：只要資料有任何一個位元不同，結果幾乎一定不同"""
    c = 0
    for b in data:
        c ^= b
        for _ in range(8):
            c = ((c << 1) ^ 0x07) & 0xFF if c & 0x80 else (c << 1) & 0xFF
    return c


# ---------- Hamming(8,4)：4 個資料位元 + 4 個檢查位元 ----------
# 位置： 1  2  3  4  5  6  7  | 8
# 內容： p1 p2 d1 p3 d2 d3 d4 | p0（整體同位元）
# 錯 1 個位元 -> 可以找出位置並修正；錯 2 個位元 -> 可以發現，但無法修正

def ham_encode(nibble: int) -> int:
    d1, d2, d3, d4 = [(nibble >> (3 - i)) & 1 for i in range(4)]
    p1 = d1 ^ d2 ^ d4
    p2 = d1 ^ d3 ^ d4
    p3 = d2 ^ d3 ^ d4
    bits = [p1, p2, d1, p3, d2, d3, d4]
    p0 = 0
    for b in bits:
        p0 ^= b
    bits.append(p0)
    return int("".join(map(str, bits)), 2)


def ham_decode(code: int):
    """回傳 (4 位元資料, 狀態)；狀態是 'ok'、'fixed'（修正了 1 個位元）或 'bad'（錯太多）"""
    c = [(code >> (7 - i)) & 1 for i in range(8)]
    s1 = c[0] ^ c[2] ^ c[4] ^ c[6]
    s2 = c[1] ^ c[2] ^ c[5] ^ c[6]
    s3 = c[3] ^ c[4] ^ c[5] ^ c[6]
    syndrome = s1 + 2 * s2 + 4 * s3          # 指出錯在第幾個位置（0 = 沒錯）
    overall = 0
    for b in c:
        overall ^= b                         # 整體同位元，0 = 對

    if syndrome == 0 and overall == 0:
        status = "ok"
    elif overall == 1:                       # 奇數個錯 -> 當成 1 個錯，修正它
        if syndrome:
            c[syndrome - 1] ^= 1
        status = "fixed"
    else:                                    # syndrome 不為 0 但整體同位元正確 -> 2 個錯
        status = "bad"
    nibble = (c[2] << 3) | (c[4] << 2) | (c[5] << 1) | c[6]
    return nibble, status


def build_frame(text: str) -> bytes:
    """文字 -> 實際要用 LED 發送的位元組"""
    cipher = xor_crypt(text.encode("utf-8"))
    if len(cipher) > 98:
        raise ValueError("太長了，最多 98 個位元組")
    frame = bytes([len(cipher)]) + cipher
    frame += bytes([crc8(frame)])
    out = bytearray()
    for b in frame:
        out.append(ham_encode(b >> 4))
        out.append(ham_encode(b & 0x0F))
    return bytes(out)


class FrameDecoder:
    """一個一個餵收到的位元組，湊滿一則訊息時回傳結果"""

    def __init__(self):
        self.reset()

    def reset(self):
        self.half = None          # 等待配對的前半（高 4 位元）
        self.frame = bytearray()
        self.fixed = 0            # 這則訊息修正了幾個位元
        self.bad = 0              # 這則訊息有幾組錯太多、修不好

    def feed(self, code: int):
        nibble, status = ham_decode(code)
        if status == "fixed":
            self.fixed += 1
        elif status == "bad":
            self.bad += 1

        result = None
        if self.half is None:
            self.half = nibble
        else:
            self.frame.append((self.half << 4) | nibble)
            self.half = None
            need = self.frame[0] + 2          # 長度 + 內容 + CRC
            if len(self.frame) >= need:
                result = self._finish(need)
        return nibble, status, result

    def _finish(self, need):
        frame = bytes(self.frame[:need])
        crc_ok = crc8(frame[:-1]) == frame[-1]
        text = xor_crypt(frame[1:-1]).decode("utf-8", errors="replace")
        result = {"text": text, "crc_ok": crc_ok, "fixed": self.fixed, "bad": self.bad}
        self.reset()
        return result

    def waiting(self):
        return self.half is not None or len(self.frame) > 0
