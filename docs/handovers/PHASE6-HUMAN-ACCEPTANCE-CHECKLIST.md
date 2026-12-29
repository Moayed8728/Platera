# Final human screen and device acceptance

Moayed owns the remaining customer integration and acceptance under his final-round
assignment. No result below is prefilled as a human pass. Use synthetic accounts
on the isolated development stack and record device, build hash, date, witness
and evidence filename for each actual result. Codex prepared these instructions.

## Current Android artifact and external prerequisites

Debug APK `C:\Platera\mobile\build\app\outputs\flutter-apk\app-debug.apk`.
SHA-256 `f120a11526355c4d99778b6ae1bfcb7741e05d9df2bd7aa09a61c2a0e6e9ed2d`.
198,196,868 bytes. Package `com.platera.platera`, version 0.1.0, min SDK 24,
target SDK 36, arm64-v8a/armeabi-v7a/x86_64, INTERNET declared. The build completed
and apksigner verified the Android Debug certificate with SHA-256
`04ecd862f6eaba71cf45735865fb7462ba9972cff43099601222b218c2a528dc`.
Its API origin is `http://localhost:8080`, compiled explicitly for USB development.

ADB listed no attached physical device or emulator in this round. No physical
startup, camera, crash, frame or memory result is claimed. The previous tablet
crash still needs the exact device/build and actual crash buffer.

`mobile/android/key.properties` and an authorized HTTPS release origin were absent.
The signed release build is blocked on those genuine credentials/endpoint inputs.
An old release APK or a debug-signed release does not provide current release
acceptance. Keep keys/passwords out of Git. After legitimate inputs are available,
follow `docs/ANDROID_RELEASE.md`, build with the approved HTTPS origin and verify
the expected release certificate and APK hash before installing/distributing it.

## Exact USB commands

Run from `C:\Platera` with the selected phone or tablet attached. Repeat separately
on both devices. The private test env/override created in this round remain under
ignored `artifacts/phase6-final`. They enable memory only in that test stack and
preserve its PostgreSQL volume.

```powershell
docker compose -p platera-phase6-final --env-file artifacts/phase6-final/stack.env -f compose.yaml -f artifacts/phase6-final/upgrade.yaml up -d
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb devices -l
$device = '<choose-device-serial>'
& $adb -s $device shell getprop ro.product.model
& $adb -s $device shell getprop ro.build.version.release
& $adb -s $device shell getprop ro.product.cpu.abilist
& $adb -s $device reverse tcp:8080 tcp:18099
& $adb -s $device install -r mobile/build/app/outputs/flutter-apk/app-debug.apk
& $adb -s $device logcat -c
& $adb -s $device shell am force-stop com.platera.platera
& $adb -s $device shell am start -W -n com.platera.platera/.MainActivity
& $adb -s $device logcat -d -b crash -v threadtime > artifacts/phase6-final/device-crash.txt
& $adb -s $device shell dumpsys gfxinfo com.platera.platera reset
```

Use `install -r` to preserve installed data. If the installed signer differs,
record that condition and resolve the signing identity before taking another
installation action. The reverse maps the device's compiled port 8080 to the
host's isolated Java port 18099. A release uses its real HTTPS endpoint and does
not depend on this USB mapping.

Measure three cold starts with force-stop/start-W, recording `TotalTime` and time
to a usable screen separately. After the workflows, collect:

```powershell
& $adb -s $device shell dumpsys gfxinfo com.platera.platera framestats > artifacts/phase6-final/device-frames.txt
& $adb -s $device shell dumpsys meminfo com.platera.platera > artifacts/phase6-final/device-memory.txt
& $adb -s $device logcat -d -b crash -v threadtime > artifacts/phase6-final/device-crash-after.txt
& $adb -s $device shell screencap -p /sdcard/platera-acceptance.png
& $adb -s $device pull /sdcard/platera-acceptance.png artifacts/phase6-final/device-acceptance.png
```

Record total/janky frames and PSS after startup and after the same flows. Profile
or legitimately signed release measurements are needed for release performance
claims. Review logs/screens for personal information before sharing. Capture only
the synthetic test app state. A screenshot is evidence of a screen, without
implying that an unperformed flow passed.

## Human checklist

| Check | Expected result | Human result / evidence |
|---|---|---|
| Registration, login, logout and account switch | Correct role screens; sign-out clears local session; the second account sees only its own records | Pending |
| Browse/search/filter/details | Prices, packages and availability match Java; paging/search remains understandable | Pending |
| Recommendation to cart | Explain requested preferences, show basket; explicit confirmation and cart revision checks apply | Pending |
| Checkout/pickup/order history/cancel | Current total and slot checked; replay creates one order; cancellation releases reservation and capacity | Pending |
| Merchant ready/collection retry | Authorized merchant transition, inventory consumed once, pickup booking retained; customer sees collection | Pending |
| Smart Pantry | Authenticated CRUD, valid units/quantities, clear storage/expiry; account isolation; no hidden consumption | Pending |
| Plans and constraints | Two/three-day planning, budget/people/allergy/diet confirmation, persistence/list/delete | Pending |
| Repair and what-if | Before/after and changed days/price shown; acceptance explicit; confirmed orders unaffected | Pending |
| Substitutions | Named curated condition and explicit consent; no automatic ingredient replacement | Pending |
| No feasible/unfinished plan | Proven refusal distinguished from bounded computation; unproven minimum says so; general unavailable reason is honest | Pending |
| Personalization | Separate consent off initially, feedback reference/version, idempotent submission, reset/withdrawal clear | Pending |
| Camera/manual fallback | Permission denial/cancellation and disabled recognition allow manual selection; taking a photo does not certify food safety | Pending |
| Memory opt-in | Separate sensitive-code notice, initially disabled per user, no inherited allergies from another context | Pending |
| Memory create/switch/limit/reset | Up to three explicit contexts; fourth asks for deletion; only selected context resets | Pending |
| Memory follow-ups | Budget/serving correction preserves confirmed food and safety facts; unchanged facts are not treated as unclear | Pending |
| Memory uncertainty/dismissal | Unresolved questions keep search blocked after unrelated messages; separate dismissal retains confirmed restrictions | Pending |
| Memory stale/expired/withdrawn | Conflict or generic ended response; no resurrection, stale result or cross-user display | Pending |
| Network recovery and accessibility | Clear retry state, large text and narrow phone/tablet layout; no old user content after account switch | Pending |
| Physical startup/camera/performance | Record phone/tablet ABI, cold starts, crash buffer, frames, PSS and real camera return | Pending |

## Decisions after the checklist

Moayed personally reviews the V16 implementation report and records his approval.
An eligible teammate records independent review of the final engineering branch;
Elnamla reviews controller/auth/privacy boundaries and Garrah reviews Merchant
stock/pickup behavior. Moayed records his own customer acceptance as the new owner.
No substitute Qaid approval is generated. Enable release memory only after those
gates and an explicit lead release decision. Keep blocked/rejected models off.
The five preserved original journey mismatches and proposed Cognitive deferrals
in `PHASE6-SCOPE-DISPOSITIONS.md` need explicit owner disposition before closure.
