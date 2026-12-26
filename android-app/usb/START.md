# PIBZU USB Test

This is an adult-only Android testing kit. Use a trusted computer, a test phone and invented nicknames. The phone streams six development lessons from the computer over a cable. It does not need a live Google account, public hosting or a paid service. The guest limit still applies. The local Firebase Authentication emulator simulates a Google identity. The disposable server supplies a verified test guardian. Do not use real family information or rely on this build for child supervision.

## Start on the computer

1. Extract the entire ZIP on Windows, macOS or Linux. Keep the APK and folders together. Install [Python 3.12](https://www.python.org/downloads/), [Node.js 22](https://nodejs.org/) and [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools). Add the platform-tools folder to PATH. Check that `adb version`, `node -v` and `npm -v` work in a new terminal.
2. On one Android 8+ test phone, set a screen lock. Enable Developer options and USB debugging, connect with a data cable, unlock and approve the computer only if you trust it. Use a local workstation with no cloud credentials. Leave ports 8115 and 9099 free.
3. From the extracted folder run `python start.py` on Windows or `python3 start.py` on macOS or Linux. Type `yes` to install dependencies in the folder and install or update **PIBZU USB Test** on the phone. Internet access is required for setup. Keep this window open and the phone connected.
4. Swipe up to change videos. Check replay, captions and sound. Open the parent area and choose **Unlock test family**. Confirm the device lock, read the notice and grant test consent if desired. Create a fictional profile, adjust quiet hours and the daily limit, then choose **Watch**. Test bookmarks, blocked categories and consent withdrawal. Reports stay on the computer.
5. Press Enter in the terminal to end the session. Disconnect the cable and disable USB debugging. Server records are temporary. Phone preferences, the guest count and local viewing totals can remain. Clear storage for **PIBZU USB Test** before starting a fresh session or uninstall it.

## Troubleshooting

- The APK alone cannot reach the test server. If a connection drops, check `adb devices`. With the original server still running, reconnect the cable, run `adb -d reverse tcp:8115 tcp:8115` and tap **Try Again**.
- If port forwarding already exists from a stopped test, inspect `adb -d reverse --list` and remove only the old PIBZU mapping with `adb -d reverse --remove tcp:8115`.
- A previous CI build may use a different debug signer. For INSTALL_FAILED_UPDATE_INCOMPATIBLE, uninstall only the earlier **PIBZU USB Test** if you accept losing its test data. The offline demo uses a different package.
- This kit excludes production credentials, cloud moderation and the web studios. The mock identity and local API are for testing only. Never expose the ports on a network.
