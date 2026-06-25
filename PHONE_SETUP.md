# Phone Setup Guide — Bidirectional Control

Connect your Android phone to IRIS for voice-controlled SMS, calls, WhatsApp, app launching, and more.

---

## Prerequisites

- Android phone (8.0+)
- Laptop and phone on the **same WiFi** (or use **Tailscale VPN** for long-distance)
- USB cable for one-time pairing

---

## Step 1: Enable Developer Options

1. Open **Settings** → **About phone**
2. Tap **Build number** 7 times until "You are now a developer!" appears

## Step 2: Enable USB Debugging

1. **Settings** → **System** → **Developer options**
2. Toggle on **USB debugging**
3. Tap **OK** on the confirmation prompt

## Step 3: Enable Wireless Debugging

1. In **Developer options**, toggle on **Wireless debugging**
2. Tap **Wireless debugging** to open its settings
3. Note the **IP address and port** shown (e.g., `192.168.1.50:39419`)

## Step 4: Install ADB on Laptop

Run the installer:

```
install.bat
```

This automatically installs ADB via `winget`. If it fails, download from:
https://developer.android.com/studio/releases/platform-tools

Extract to `C:\platform-tools` and add that folder to your system PATH.

Verify ADB is working:

```
adb version
```

## Step 5: Pair Phone with Laptop (One-Time)

1. On your phone, tap **Wireless debugging** → **Pair device with pairing code**
2. Note the IP, port, and 6-digit code shown
3. On your laptop, run:

```
adb pair IP_ADDRESS:PAIRING_PORT
```

Example: `adb pair 192.168.1.50:39419`

4. Enter the 6-digit code when prompted
5. You should see "Successfully paired"

## Step 6: Connect

After pairing, connect to the phone's main ADB port:

```
adb connect PHONE_IP:5555
```

Example: `adb connect 192.168.1.50:5555`

You should see "connected to 192.168.1.50:5555".

To verify the connection:

```
adb devices
```

## Step 7: Connect via IRIS

Start IRIS and say:

> "Connect to my phone at 192.168.1.50"

Then test with:

> "Phone status"
> "What's my battery?"
> "Open WhatsApp on my phone"
> "Send an SMS to [number] saying [message]"

## Step 8: Tailscale VPN (Optional — For Long-Distance)

If your phone and laptop are on different networks:

1. Install [Tailscale](https://tailscale.com/download) on **both** devices
2. Sign in to the same Tailscale account on both
3. Both devices will get permanent `100.x.x.x` virtual IPs
4. Use the Tailscale IP instead of the local WiFi IP when connecting
5. Pairing only needs to happen once — reconnections via Tailscale IP work globally

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `adb: device unauthorized` | On your phone, check the USB debugging authorization prompt and tap **Allow** |
| `no devices/emulators found` | Run `adb kill-server` then `adb connect IP:5555` again |
| Wireless debugging keeps turning off | Some phones disable it after reboot — re-enable it in Developer options |
| ADB command timeout | Ensure phone screen is **on and unlocked**. Some phones block ADB when locked |
| `send_whatsapp` fails | The UI may have changed. Try `phone_search_apps` then say "open WhatsApp" and use `phone_tap_label` to navigate |

---

## Available Phone Commands

| Say this | What it does |
|----------|-------------|
| "Phone status" | Show connection, battery, model |
| "Connect to my phone at 192.168.x.x" | Connect via ADB |
| "Disconnect my phone" | Disconnect ADB |
| "Send SMS to +1234567890 saying..." | Send text message |
| "Call +1234567890" | Make a phone call |
| "Open WhatsApp on my phone" | Launch an app |
| "Send WhatsApp to [contact] saying..." | Automated WhatsApp via UI |
| "What's my battery?" | Battery level + charging status |
| "Read my notifications" | Recent phone notifications |
| "Find my contacts named [name]" | Search contacts |
| "Type [text] on my phone" | Type text on screen |
| "Tap [label] on my phone" | Tap a button by its text |
| "Take a screenshot of my phone" | Capture phone screen |
| "Search for apps matching [keyword]" | Find installed apps |
