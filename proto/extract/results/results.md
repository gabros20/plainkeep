## OCR / text extraction: CER (case and punctuation normalised; lower is better)

| fixture | lang | pdftotext | qwen3-vl | tesseract | vision | vision+rows | qwen3-vl(pdf) | tesseract(pdf) | vision(pdf) |
|---|---|---|---|---|---|---|---|---|---|
| img_social | en |  | 0.000 | 0.000 | 0.000 | 0.000 |  |  |  |
| img_hu_para | hu |  | 0.000 | 0.000 | 0.012 | 0.012 |  |  |  |
| img_receipt | en |  | 0.208 | 0.073 | 0.387 | 0.004 |  |  |  |
| img_phone_en | en |  | 0.000 | 0.000 | 0.000 | 0.000 |  |  |  |
| img_phone_hu | hu |  | 0.024 | 0.000 | 0.024 | 0.024 |  |  |  |
| img_two_col | en |  | 0.000 | 0.000 | 0.000 | 0.711 |  |  |  |
| img_code | en |  | 0.000 | 0.018 | 0.000 | 0.000 |  |  |  |
| img_slide | en |  | 0.000 | 0.056 | 0.000 | 0.000 |  |  |  |
| img_lowcon | en |  | 0.000 | 0.000 | 0.000 | 0.000 |  |  |  |
| img_hu_receipt | hu |  | 0.032 | 0.052 | 0.430 | 0.028 |  |  |  |
| pdf_scan | en+hu | 1.000 |  |  |  |  | 0.003 | 0.001 | 0.001 |
| pdf_digital | en+hu | 0.000 |  |  |  |  |  | 0.000 | 0.021 |
| funsd_0 | en |  | 0.122 | 0.222 | 0.127 | 0.127 |  |  |  |
| funsd_1 | en |  | 0.485 | 0.624 | 0.503 | 0.490 |  |  |  |
| funsd_2 | en |  | 0.132 | 0.158 | 0.137 | 0.133 |  |  |  |
| funsd_3 | en |  | 0.186 | 0.706 | 0.191 | 0.161 |  |  |  |
| img_phone_hard | en |  | 0.000 | 1.000 | 0.000 | 0.294 |  |  |  |

## OCR cost per engine (median over fixtures)

| engine | mean CER | mean CER (funsd, bag-F1) | median s/page | max RSS MB | deterministic (text identical x2) |
|---|---|---|---|---|---|
| pdftotext | 0.500 | - | 0.01 | 10 | 2/2 |
| qwen3-vl | 0.024 | 0.953 | 7.01 | 4992 | 15/15 |
| tesseract | 0.109 | 0.642 | 0.36 | 80 | 15/15 |
| vision | 0.078 | 0.921 | 0.21 | 67 | 15/15 |
| vision+rows | 0.098 | 0.921 | 0.21 | 67 | 15/15 |
| qwen3-vl(pdf) | 0.003 | - | 6.53 | 4769 | 1/1 |
| tesseract(pdf) | 0.001 | - | 0.26 | 114 | 2/2 |
| vision(pdf) | 0.011 | - | 0.22 | 57 | 2/2 |

## Speech: WER (case and punctuation normalised)

| fixture | lang | audio s | apple-speech | gemma4-e4b-audio | whisper-small-auto | whisper-small-forced | whisper-small.en-tdrz | whisper-turbo-auto | whisper-turbo-forced |
|---|---|---|---|---|---|---|---|---|---|
| tts_en_samantha | en | 5 | 0.000 | 0.000 | 0.000 | 0.000 |  | 0.000 | 0.000 |
| tts_en_daniel | en | 5 | 0.111 |  | 0.111 | 0.111 |  | 0.111 | 0.111 |
| tts_en_numbers | en | 5 | 0.562 |  | 0.562 | 0.562 |  | 0.562 | 0.562 |
| tts_hu_tunde | hu | 7 | ERR | 0.308 | 0.538 | 0.538 |  | 0.000 | 0.000 |
| tts_hu_tunde2 | hu | 7 | ERR |  | 0.400 | 0.400 |  | 0.200 | 0.200 |
| aud_meeting | en | 27 | 0.076 | 0.045 | 0.000 | 0.000 | 0.000 | 0.015 | 0.015 |
| libri_6930-75918-0000 | en | 4 | 0.000 | 0.000 | 0.125 | 0.125 |  | 0.000 | 0.000 |
| libri_6930-75918-0001 | en | 14 | 0.000 | 0.023 | 0.047 | 0.047 |  | 0.000 | 0.000 |
| libri_6930-75918-0002 | en | 5 | 0.000 |  | 0.000 | 0.000 |  | 0.000 | 0.000 |
| libri_6930-75918-0003 | en | 23 | 0.000 | 0.000 | 0.000 | 0.000 |  | 0.000 | 0.000 |
| libri_6930-75918-0004 | en | 11 | 0.032 |  | 0.032 | 0.032 |  | 0.032 | 0.032 |
| aud_long10 | en | 623 | 0.021 |  |  | 0.033 |  | 0.025 |  |
| fleurs_hu_0 | hu | 12 | ERR | 0.765 | 0.529 | 0.529 |  | 0.235 | 0.235 |
| fleurs_hu_1 | hu | 12 | ERR | 0.360 | 0.400 | 0.400 |  | 0.160 | 0.160 |
| fleurs_hu_2 | hu | 10 | ERR |  | 0.500 | 0.500 |  | 0.286 | 0.286 |
| fleurs_hu_3 | hu | 18 | ERR |  | 0.222 | 0.222 |  | 0.037 | 0.037 |
| fleurs_hu_4 | hu | 12 | ERR |  | 0.467 | 0.467 |  | 0.133 | 0.133 |

## Speech cost and determinism

| engine | mean WER en (human) | mean WER hu (human) | median RTF | max RSS MB | text identical x2 | segments identical x2 |
|---|---|---|---|---|---|---|
| apple-speech | 0.006 | - | 0.051 | 22 | 9/9 | 9/9 |
| gemma4-e4b-audio | 0.008 | 0.562 | 0.215 | 4125 | 8/8 | 0/0 |
| whisper-small-auto | 0.041 | 0.424 | 0.128 | 904 | 16/16 | 16/16 |
| whisper-small-forced | 0.041 | 0.424 | 0.085 | 945 | 16/16 | 16/16 |
| whisper-small.en-tdrz | - | - | 0.063 | 906 | 1/1 | 1/1 |
| whisper-turbo-auto | 0.006 | 0.170 | 0.206 | 940 | 16/16 | 16/16 |
| whisper-turbo-forced | 0.006 | 0.170 | 0.157 | 896 | 16/16 | 16/16 |

## Failed runs

- apple-speech on fleurs_hu_0: `unsupported/failed: locale hu_HU not supported by SpeechTranscriber; supported hu? []`
- apple-speech on fleurs_hu_1: `unsupported/failed: locale hu_HU not supported by SpeechTranscriber; supported hu? []`
- apple-speech on fleurs_hu_2: `unsupported/failed: locale hu_HU not supported by SpeechTranscriber; supported hu? []`
- apple-speech on fleurs_hu_3: `unsupported/failed: locale hu_HU not supported by SpeechTranscriber; supported hu? []`
- apple-speech on fleurs_hu_4: `unsupported/failed: locale hu_HU not supported by SpeechTranscriber; supported hu? []`
- apple-speech on tts_hu_tunde: `unsupported/failed: locale hu_HU not supported by SpeechTranscriber; supported hu? []`
- apple-speech on tts_hu_tunde2: `unsupported/failed: locale hu_HU not supported by SpeechTranscriber; supported hu? []`
