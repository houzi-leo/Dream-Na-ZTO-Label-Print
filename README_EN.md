# Dream-Na ZTO Label Print

> Brand **Dream-Na** | Author **Houzileo** | Published by **Xiyue Culture Studio**

An Android tool for handling shipping labels: paste order text to extract sender and recipient details, review 12 fields, apply a courier template, and print through a Bluetooth printer. Core processing runs on the device; the OCR step can optionally use a cloud endpoint.

> **Compatibility**: Verified only with the **Deli 382W (Bluetooth version)** printer. Other printer models have not been validated. TSPL output on other devices needs your own testing.

> This is the open-source build of a personal tool. All sample data is fictional placeholder content - no real names, phone numbers, or addresses.

[中文 README](README.md)

## Features

- **Order parsing**: Paste order text or run OCR on a screenshot to auto-fill 12 fields (waybill number, three-segment code, sorting hub, sender/recipient name, phone and address, sender code, item, date).
- **Field review**: All fields in a single two-column grid; edits sync to the label preview and print commands in real time.
- **Courier template**: Built-in ZTO TSPL template (validated on a physical printer). All 12 fields - waybill number, three-segment code, sorting hub and others - are reviewed in one pass.
- **Label preview**: Live in-app rendering with a JsBarcode-generated barcode at physical scale.
- **Bluetooth printing**: Send TSPL commands directly to a paired Bluetooth printer. Includes a test-page function.
- **TSPL export**: Copy the generated TSPL command text for other print pipelines.

## Tech stack

| Layer | Technology |
|---|---|
| Host | Android (minSdk 29 / targetSdk 34, arm64-v8a) |
| UI | HTML + CSS + vanilla JS in a WebView |
| OCR | RapidOCR (on-device, bundled model) |
| Barcode | JsBarcode.all.min.js (local, no network calls) |
| Printing | Bluetooth SPP -> TSPL commands |
| Build | Gradle 8.9 + JDK 17 |

## Project structure

```
.
├── app/                       Main Android project (WebView host + web assets)
├── tools/
│   ├── BluetoothProbe/        Standalone Bluetooth/TSPL debug tool
│   ├── 面单TSPL渲染器.py       TSPL -> PNG verification renderer
│   └── 打印校准表.json         Field coordinate calibration data
├── verify/                    TSPL / template / layout gate scripts
├── docs/                      Feature notes, template specs, build guide, print-diff analysis
└── screenshots/               UI screenshots (no real data)
```

## Build

See [docs/构建指南.md](docs/构建指南.md) (Chinese). Requires JDK 17, Gradle 8.9, Android SDK 34.

```bash
cd <project root>
bash build.sh                # default: assembleDebug
```

The release signing key is not distributed with the repo. To publish your own build, generate a keystore and enable the signing config as noted in `app/build.gradle`.

## Installable APK

Prebuilt packages are on the [Releases page](https://github.com/houzi-leo/Dream-Na-ZTO-Label-Print/releases) (current version v1.2.1). Installation requires enabling "Install unknown apps" in Android settings. This is a self-signed package and does not depend on any app store.

## Privacy and data

See [SECURITY.md](SECURITY.md). All text, code, and screenshots in this repo use fictional placeholder data. The app does not collect or upload label data unless you explicitly configure a cloud OCR endpoint.

## Verification gates

After changing a TSPL template or field coordinates, run these scripts to check for regressions:

```bash
python3 verify/lint_multi.py --courier all
python3 "verify/lint_t spl.py"
python3 verify/verify_template_source.py
python3 verify/verify_template_switch.py
python3 verify/verify_layout.py --courier all
```

## Support

If this tool saves you time, a **Star** on GitHub is the best support - it also helps others find it. The app shows a one-time reminder on first launch.

## License

MIT - see [LICENSE](LICENSE).
