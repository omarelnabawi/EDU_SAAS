# PDF extraction test (input for V3, book upload)

Date: 2026-12-11. Machine: Omar's laptop (8 CPU, 7 GB RAM, no GPU). Docling 2.158.0 (CPU),
EasyOCR (ar+en), Gemini `gemini-3.5-flash-lite` (page image → Markdown + LaTeX).

## Sample books (public, from archive.org)
| File | Kind | Text layer |
|---|---|---|
| Social studies, ministry book, grade 4 primary, term 1 (92 pages) | official book, colour, boxes and maps | mostly good; some letters reordered (`املربّع` for `المربّع`), stray control characters |
| Math, grade 1 prep, term 1, teacher's booklet (63 pages) | fractions, `س`, Arabic digits | **unusable**: legacy font encoding (`اٌؼذد` for `العدد`) |

## Results per method (same pages)
| Method | Social studies p16 | Math p4 | Time per page |
|---|---|---|---|
| Docling, text layer | good headings; the objectives table was lost (it is an image); some line-order mixing around line breaks | garbage (follows the broken encoding) | ~1–3 min incl. layout models |
| Docling + EasyOCR (full-page OCR) | **poor**: word order scrambled, words missing | not reached | several minutes |
| Docling + formula model | — | **did not finish one page in 28 minutes** (CPU) | — |
| **Gemini 3.5 flash-lite (image)** | **very good**: table kept, diacritics kept; 1 typo (`لننتفاعل`) and one Persian `ی` | **good**: fractions and `س` as LaTeX; 4 small errors in ~25 items (`٪` misread twice, `٨` read as `2`, an extra minus sign) | ~11 s, ~1,700 tokens |

## Bad-page detector (works)
Cheap checks on the text layer separate good pages from broken ones:
- Arabic letters present, but **no common words** (`في`, `من`, `على`, `إلى`, `التي`, `الذي`) → broken encoding (math booklet: 0 common words on every sampled page; social studies: 3–21).
- Reversed common words (`يف`, `نم`, `ىلع`) → reversed text.
- Arabic presentation forms (U+FB50–U+FDFF, U+FE70–U+FEFF), `(cid:…)`, U+FFFD → shaping/font problems.
- Little or no text on a page that has an image → scanned page.

## Conclusions for the V3 spec
1. **Gemini (page image) is the most accurate extractor here**, for both prose and math, and it is an API call, so it can run on the free Render server; Docling needs ~2 GB RAM and runs only on the laptop.
2. **Docling's Arabic OCR is not usable**, and its formula model is too slow on CPU.
3. **Docling's text layer is still useful** for clean books: free, unlimited, good headings, which help split the book into units and lessons.
4. **Every extracted page needs human review**, especially math (symbols such as `٪`, digits, signs). The review screen should show the page image next to the text.
5. Normalise Persian `ی`/`ک` to Arabic `ي`/`ك` after extraction.
6. A 100-page book ≈ 100 Gemini calls ≈ 170K tokens. A job that hits the free daily quota must pause and resume later. That fits the "save as draft and continue later" requirement.
