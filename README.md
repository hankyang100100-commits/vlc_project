# VLC: Encrypted Visible Light Communication

Send **encrypted** text messages between two microcontrollers using light. One LED transmits, and a second LED acts as the light sensor. The link includes **automatic error correction** and a **CRC check**.

```
PC (send_text.py) ──USB──▶ ESP32-S3 ──💡 light 💡──▶ LED sensor ─▶ Arduino Uno ──USB──▶ PC (receive_text.py)
 encrypt & encode        store in flash, send on button press        read light level, decide 0/1     correct errors & decrypt
```

## Features

- **Visible light transmission**: LED on = 1, LED off = 0, using a UART-style frame (start bit + 8 data bits + stop bit).
- **LED as a light sensor**: uses the photovoltaic effect of the LED's PN junction, so no photoresistor or photodiode is needed.
- **Encryption**: XOR stream cipher; only a receiver with the key can recover the text.
- **Automatic error correction**: extended Hamming(8,4) code corrects any 1-bit error and detects 2-bit errors in each 4-bit block.
- **CRC-8 check**: verifies that the whole message arrived intact.
- **Button-triggered sending**: the message is stored in the ESP32's flash memory, survives power loss, and is sent once per button press.
- **Unicode support**: text is encoded as UTF-8, so Chinese and other languages work.

## Repository Structure

```
vlc_project/
├── vlc_python/          PC-side programs
│   ├── send_text.py     type a message, encrypt/encode it, store it on the ESP32
│   ├── receive_text.py  read data from the Arduino, correct errors, decrypt
│   ├── vlc_codec.py     shared encryption, CRC and Hamming functions
│   └── requirements.txt
├── vlc_tx/              transmitter (ESP32-S3, PlatformIO project)
└── vlc_rx/              receiver (Arduino Uno, PlatformIO project)
```

## Hardware and Wiring

| Side | Part | Connection |
|---|---|---|
| Transmitter (ESP32-S3) | LED | G21 → 470 Ω resistor → LED anode (long leg); LED cathode (short leg) → GND |
| | Button module | VCC → **3V3** , GND → GND, OUT → G47 |
| Receiver (Arduino Uno) | LED (used as sensor) | LED anode (long leg) → A0; LED cathode (short leg) → GND (no resistor) |

Point the two LEDs at each other about 1–2 cm apart. A paper tube or black tape around them helps block ambient light.

## How to Run

1. **Install the Python package**
   ```
   cd vlc_python
   pip install -r requirements.txt
   ```
2. **Set the COM ports**: run `python -m serial.tools.list_ports`, then update `TX_PORT` in `send_text.py`, `RX_PORT` in `receive_text.py`, and `upload_port` in both `platformio.ini` files to match your system.
3. **Flash the boards**: open `vlc_tx` and `vlc_rx` in PlatformIO and upload each one.
4. **Store a message**: run `python send_text.py`, type your text, and wait for `SAVED`.
5. **Start receiving**: run `python receive_text.py`. The receiver measures the dark level at startup, so keep the transmitter LED off at that moment.
6. **Send**: press the button on the ESP32. The receiver prints the decoded text and the CRC result.

> A COM port can only be used by one program at a time. Close any running Python script or serial monitor before uploading firmware.

## How It Works

### Message frame

```
text → UTF-8 → XOR encrypt → [length][ciphertext...][CRC-8] → split each byte into two 4-bit halves → Hamming(8,4) encode each half → send with LED
```

The receiver reverses the steps: Hamming decode and correct → rebuild bytes → check CRC → XOR decrypt → text.

### LED as a sensor (integrating read)

An LED has junction capacitance, and the photocurrent it produces is very small. Before each measurement, the receiver drives A0 LOW as an output to discharge the LED, then switches A0 back to input and lets the photocurrent charge it for a fixed time. It then reads the voltage with `analogRead()`. More light produces a higher voltage.

### Adaptive threshold

For every byte, the threshold for deciding 0 or 1 is the average of the start bit's brightness and the dark level measured at startup. This keeps decoding reliable when the distance or ambient light changes.

### Key parameters

| Parameter | Value | Meaning |
|---|---|---|
| `BIT_US` | 100000 µs | 100 ms per bit; must match on both boards |
| Time per byte | about 1.1 s | 1 start + 8 data + 2 stop bit periods |
| Max message length | 98 bytes | each Chinese character uses 3 bytes |

## Limitations

- Slow (about 1 byte per second) and short range (about 1–2 cm).
- Sensitive to ambient light; shielding is needed.
- - XOR encryption is for demonstration only and is **not secure**. It was chosen to keep the cipher simple enough to explain and debug. A real application should use a standard algorithm such as AES-GCM. The ESP32-S3 has hardware AES support, but the Arduino Uno has only 2 KB of RAM, which makes a full AES implementation difficult on that board.

## References

- R. W. Hamming, "Error Detecting and Error Correcting Codes," *Bell System Technical Journal*, 1950.
- P. Dietz, W. Yerazunis, D. Leigh, "Very Low-Cost Sensing and Communication Using Bidirectional LEDs," MERL Technical Report TR2003-35, 2003.
- CRC-8 (polynomial 0x07) and UART serial framing: standard methods in digital communication.
