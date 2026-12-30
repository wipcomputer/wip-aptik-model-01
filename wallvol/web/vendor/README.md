# Vendored scripts

Third-party scripts the pages use, kept here so the panel works on a home network
with no internet and nothing is loaded from a CDN. Each is the unmodified
upstream file; the pages check it with the SHA-384 below (`integrity`).

| File | Version | From | License | SHA-384 |
|---|---|---|---|---|
| `qrcode.min.js` | qrcodejs 1.0.0 | cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/ | MIT, `LICENSE-qrcodejs.txt` | `3zSEDfvllQohrq0PHL1fOXJuC/jSOO34H46t6UQfobFOmxE5BpjjaIJY5F2/bMnU` |
| `three/three.module.js` | three.js 0.160.0 | cdn.jsdelivr.net/npm/three@0.160.0/build/ | MIT, `three/LICENSE.txt` | `61S/Nu32S3E5+n+KpCOTb2eRYps6fVKm+9Gz1QBvSePFthb46f063Aa/qe/lykFZ` |
| `three/addons/controls/OrbitControls.js` | three.js 0.160.0 | …/examples/jsm/controls/ | MIT | `qlO/ZugKPxAQUAvTlQoo0QECzxJIJySZmCF/DHdb2Xn/hHndFwX/vfUAC9Hbk6LP` |
| `three/addons/loaders/STLLoader.js` | three.js 0.160.0 | …/examples/jsm/loaders/ | MIT | `iUykpV7CnAlHYQ2KS0JYVxQcsk6JdCjM1k3R0BuPqwd5p2g2A8HioqUrteJrWZKo` |

To update one: download the new file, check it against the hash the project
publishes (or compute `openssl dgst -sha384 -binary FILE | openssl base64 -A`),
and change the hash in `wallvol/web/index.html` or `hardware/viewer.html`.
