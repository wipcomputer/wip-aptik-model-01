# Datasheets

Source links to the maker's datasheet or drawing for every part we buy, so the
3D model (`hardware/cad/model.py`) and the parts list can always be checked
against the maker's current documentation.

**Each file is its maker's copyright and is not covered by this repo's license.**
The PDFs, images, and CAD files are not redistributed here; download the current
version directly from each source link.

| Part | Source | Checked | Used for |
|---|---|---|---|
| Newhaven NHD-2.9-376960AF-ASXP-CTP, 2.9" 376×960 touch display | https://newhavendisplay.com/content/specs/NHD-2.9-376960AF-ASXP-CTP.pdf | 2026-10-15 | outline, picture area, thickness, ribbon (model.py: LCD_*, VA_*, FPC_W) |
| Bourns PEC11R rotary encoder (we use PEC11R-4215F-S0024: 15 mm D shaft, switch, 24 detents) | https://www.bourns.com/docs/Product-Datasheets/PEC11R.pdf | 2026-10-17 | body, M7 bushing, shaft, D flat, pins, nut and washer (ENC_*) |
| Kilo OED knurled knob (OEDNI-90, 6 mm) | https://www.kilointernational.com/s/OED_PNB_fv3_v.png | 2026-10-17 | 23.4 × 15.9, nut recess, bore (KNOB_*) |
| Cliff KMK25 knob (an alternative) | https://static.rapidonline.com/pdf/32-1996_v1.pdf (a reseller's copy of Cliff's sheet) | 2026-10-17 | not used yet |
| Leviton 80409, 2-gang Decora wall plate | https://leviton.com/content/dam/leviton/residential/product_documents/none/80409.png | 2026-10-17 | 115.9 × 114.3, opening, gang pitch, screw holes (PLATE_*) |
| Leviton 80309-S, 2-gang screwless plate | https://leviton.com/content/dam/leviton/residential/product_documents/dimensional_drawing/dimensional-drawing_2-gang-screwless.pdf | 2026-10-17 | the screwless option (115.9 × 117.1 × 6.5) |
| Carlon B225R, 2-gang old-work box | https://www2.elliottelectric.com/Media/B225RUPC-TAB-2 (Thomas & Betts drawing WSD-AC02072, a distributor's copy) | 2026-10-17 | body, bosses 83.4 apart, cut-out (BOX_*) |
| Espressif ESP32-S3-DevKitC-1 v1.1 (PDF and DXF) | https://dl.espressif.com/dl/schematics/esp_idf/DXF_ESP32-S3-DevKitC-1_V1.1_20220429.pdf (and .dxf) | 2026-10-17 | 62.74 × 25.40, header rows, USB ports (DEV_*) |
| Espressif ESP32-S3-WROOM-1 module | https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf | 2026-10-17 | 18 × 25.5 × 3.1 |
| Harwin R25-3001602, M2.5 × 16 mm male-female standoff | https://content.harwin.com/asset/0cdcf87d-107a-477c-9f1a-90d2e76937f5/DRG-01992-Technical-Drawing-Datasheet-R25-300-pdf.pdf | 2026-10-17 | 5.0 across flats, male thread 5 |
| ASME B18.6.3 machine screw heads (binding, flat, round) | https://cdn2.shopify.com/s/files/1/0056/7856/3437/files/Machinebindtrusshds.pdf, https://cdefasteners.com/sites/default/files/product-specs/machineflathds.pdf (distributors' tables; the sizes we use are in PARTS.md) | 2026-10-17 | #6-32 heads: box and plate screws |

Not found as a maker's drawing yet: the 44-pin ESP32-S3 screw-terminal expansion board (about
80 × 58, holes near the corners: measure one), the 40-pin 0.5 mm FPC adapter, a Micro-USB
right-angle plug, Lutron Claro plates.
