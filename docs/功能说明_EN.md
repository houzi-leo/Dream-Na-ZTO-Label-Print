# Feature Notes

## Main flow

1. **Enter order**: Paste order text (waybill number plus sender/recipient details), or extract text from a screenshot via OCR.
2. **Parse and fill**: Tap "Parse"; the app extracts 12 fields by rule and fills the form.
3. **Review fields**: Two-column single-page layout; edit any field directly. Label preview and print commands update in real time.
4. **Courier template**: Uses the ZTO TSPL template (validated on a physical printer). Field coordinates match printed output.
5. **Preview / Print**: "Preview Label" opens the full-size label; "Print Label" sends TSPL commands over Bluetooth SPP.

## 12 fields

| Group | Fields |
|---|---|
| Waybill | Waybill number, three-segment code, sorting hub |
| Sender | Name, phone, address, sender code |
| Recipient | Name, phone, address |
| Other | Item, date |

## OCR pipeline

- On-device: RapidOCR, model bundled in the APK, works offline.
- Cloud (optional): You can enter your own OCR endpoint and API key in settings; no network calls are made if left empty.

## Bluetooth printing

- First use requires Bluetooth and location permission (Android 10+ needs location to scan for Bluetooth devices).
- Labels are sent as TSPL commands after pairing; a test page is available for calibration.
- For print-offset issues see [打印差异归因与门禁规则.md](打印差异归因与门禁规则.md) (Chinese).

## Compatibility

Verified only with the **Deli 382W, Bluetooth version** printer. Other models are unvalidated - TSPL behaviour and field coordinates may differ and need your own testing.

## Sample data

All samples in this repo are fictional placeholders, for example:

```
Waybill: 70000000000001
From: Zhang San 13800000000 1 Example Rd, Chaoyang, Beijing
To:   Li Si   13800000001 2 Example Rd, Chaoyang, Beijing
```
