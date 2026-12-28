# Building and installing the Android app

The commands below have **not been run with the new signing setup**: the computer used for this change has no Android SDK. Record the result in the [Phase 6 handover](handovers/MKT-PHASE6-REFINEMENT.md) after the first build.

## Why an APK may not install or start

| Symptom | Likely cause | What to do |
|---|---|---|
| "App not installed" or "package appears to be invalid" | The release APK had no signature, because the project had no release signing. Fixed in `android/app/build.gradle.kts` | Build again |
| "App not installed" over an older copy | The two copies were signed with different keys | Uninstall the old copy first. This signs the user out |
| `INSTALL_FAILED_NO_MATCHING_ABIS`, or it closes at once with `couldn't find "libflutter.so"` | The APK was built by `flutter run` for the emulator's x86_64 processor. Tablets are normally arm64 | Use `flutter build apk`, which includes every processor type |
| "Can't reach PLATERA" on a real device | `10.0.2.2` works only inside an emulator | Build with the address of a server the device can reach |
| "This copy of PLATERA can't connect" | A release was built without an HTTPS `PLATERA_API_BASE_URL` | Build again with the address |

## Debug APK for a tablet on USB

```bash
cd mobile
flutter build apk --debug --dart-define=PLATERA_API_BASE_URL=http://localhost:8080
adb reverse tcp:8080 tcp:8080
adb install -r build/app/outputs/flutter-apk/app-debug.apk
```

`adb reverse` lets the tablet reach the backend on this computer over the cable.

## Signed release APK

Create the key once. Keep it and its passwords outside Git, with a backup: updates must use the same key.

```bash
keytool -genkey -v -keystore ~/platera-release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias platera
```

Create `mobile/android/key.properties` (already ignored by Git):

```properties
storeFile=/absolute/path/platera-release.jks
storePassword=...
keyAlias=platera
keyPassword=...
```

Then build and check the signature:

```bash
flutter build apk --release --dart-define=PLATERA_API_BASE_URL=https://your-server.example
apksigner verify --print-certs build/app/outputs/flutter-apk/app-release.apk
```

Without `key.properties` the release is signed with the computer's debug key. That installs for testing but must not be shared.

## Recording a crash on a device

```bash
adb devices
adb shell getprop ro.product.cpu.abilist
adb logcat -c
adb shell monkey -p com.platera.platera 1
adb logcat -d -v time "*:E" flutter:V > crash.txt
```

Read `crash.txt` before sharing it and remove personal details.

## Phase 6 device verification

The [coordination handoff](handovers/PHASE6-COGNITIVE-COORDINATION.md) records a
successful debug build and signature check. Run the signed build only with the
authorized release key and the actual HTTPS Java origin. Verify its signer
against the expected release certificate before distribution.

Run the following on an authorized USB phone and tablet separately. Use the
device serial from `adb devices -l` when more than one device is attached. Start
the development Java backend on port 8080 for debug. The release APK uses its
compiled HTTPS origin. Record ABI, Android version, device model, APK checksum
and the test account role alongside each result.

```powershell
adb -s <serial> shell getprop ro.product.cpu.abilist
adb -s <serial> reverse tcp:8080 tcp:8080
adb -s <serial> install -r mobile/build/app/outputs/flutter-apk/app-debug.apk
adb -s <serial> shell am start -W -n com.platera.platera/.MainActivity
adb -s <serial> logcat -d -b crash -v threadtime > platera-crash.txt
adb -s <serial> shell dumpsys gfxinfo com.platera.platera reset
# Perform the agreed customer run on the device, then collect:
adb -s <serial> shell dumpsys gfxinfo com.platera.platera framestats > platera-frames.txt
adb -s <serial> shell dumpsys meminfo com.platera.platera > platera-memory.txt
```

For startup latency, use `am start -W` after force-stopping the app between at
least three cold runs. Record `TotalTime` where available, plus time to a usable
screen measured separately. For dropped frames, prioritize the release build and
record the reported total and janky frame counts during the same scripted flows
on both devices. Record total PSS after startup and after the flows. If startup
crashes, keep the crash buffer, the device ABI, and the exact build ID. Review
logs for personal data before sharing.

Check cold start, sign-in, lost-network recovery, shopping and pickup checkout,
English/Malay requests, pantry changes, saved plans, repair, budget and
ingredient what-ifs, feedback consent/reset, and the manual camera fallback.
Use synthetic accounts and inventory on an isolated development backend.
