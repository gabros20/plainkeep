---
type: source
id: pk_4a2f71afacb9
title: img code
captured: 2026-11-26
created: 2026-11-26
origin: synthetic fixture
kind: image
media_type: image/png
width: 900
height: 340
extracted_by: apple-vision macOS 27.2.0 rev3
extractor_model: VNRecognizeText accurate
extracted_at: "2026-11-26T18:30:00Z"
text_language: en-US
text_confidence: 0.929
extracted_sha256: 563756c306f7fe3755325a9162c2440db8a53e09cb3ebde4aa6d2a2bec2e87f3
file: "[[img-code.png]]"
file_sha256: 54a189a6998481e0eeb412f49f4168d8430f46200800c9ac14a2c1070536c139
bytes: 30643
---

# img code

![[img-code.png]]

## Text in image

```text
def fetch (url, retries=3):
for i in range(retries):
r = session.get (url, timeout=10)
if r.status_code == 200:
return r.json () ["items"]
time. sleep (2 ** i)
raise RuntimeError(f"gave up on {url}")
```

## Notes
