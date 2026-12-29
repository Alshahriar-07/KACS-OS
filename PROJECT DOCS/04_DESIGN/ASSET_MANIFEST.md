# Asset Manifest

> Canonical asset inventory for STEP 01. Last updated: 2026-12-29.
> The actual on-disk directory is `Assest/` (capital `A`). Preserve this exact spelling (ADR-017); do not rename it to `assets` or use lowercase `assest/` in active documents. `PLAN/` files keep the legacy lowercase spelling as a historical archive.

## Preservation rules

- All original files are preserved byte-for-byte. Do not overwrite, rename, recolor, crop, or replace them.
- Do not generate new artwork during STEP 01. Derived boot/theme variants require later approval and new files.
- The machine-readable baseline used by `scripts/validate_repo.py` and the tests is `tests/fixtures/asset_manifest.json`.
- **Asset count discrepancy:** the STEP 01 brief expected 11 existing files, but the repository contains **10** (8 JPEG, 1 PNG, 1 ICO). No 11th file exists anywhere in the workspace. This is recorded as OQ-022 in `OPEN_QUESTIONS.md`; no file was invented.
- **Missing referenced asset:** the legacy design text referenced `mark.png`, which does not exist in `Assest/`. The reference in the active design specification was corrected to mark it as missing (OQ-019); no artwork was generated.
- **Reuse rights:** no asset license or provenance record exists yet (OQ-018).

## Existing files (10)

All hashes below are SHA-256 of the current file bytes. "Baseline match" means the file matches the STEP 01 baseline commit and `tests/fixtures/asset_manifest.json`.

| Exact filename (path) | Format | Dimensions | Size (bytes) | SHA-256 | Intended usage | Validation status |
|---|---|---|---|---|---|---|
| `Assest/banner.jpeg` | JPEG | 1344x756 | 285625 | `824e99af24399764849e082dd8e28031cd83882d5740e11b7ff804292f320c18` | Repository/documentation banner and README header artwork candidate | Present; decodes as JPEG; baseline match. Text reads "KALI AGENTIC CYBER SYSTEM OS" (OQ-019). Original preserved. |
| `Assest/Boot/Bootpage.jpeg` | JPEG | 1344x756 | 194964 | `957aaa85bb1b3425acd6b244c341d363da46b0234f964510e81cc2b47aaa33ca` | Boot splash (Plymouth) visual candidate | Present; decodes as JPEG; baseline match. Boot integration not implemented. |
| `Assest/Boot/grub-background.jpeg` | JPEG | 1344x756 | 302848 | `febbf188cb969cd1f46b5ed6029d75b9722b76caf62eca0819108cc8aef084af` | GRUB2 boot-menu background visual candidate | Present; decodes as JPEG; baseline match. GRUB readability/conversion not tested. |
| `Assest/icon.ico` | ICO | 32x32 | 4286 | `e201a09ef53c79f66c862296ffcefc947c4bfbfa731690f92f6a0976fc1fd275` | Application/desktop icon candidate (single 32x32, 32-bpp image) | Present; decodes as ICO; baseline match. Other icon sizes not supplied. |
| `Assest/icon.png` | PNG | 1024x1024 | 1121410 | `e8b9144f7659fa1a2c69db364fdc5ac46f26e40fd38139fa89506b621d11dbb7` | Primary brand/app icon source candidate | Present; decodes as PNG; baseline match. Derived sizes need separate approval. |
| `Assest/Wallpaper/01.jpeg` | JPEG | 1344x756 | 477732 | `99b98844b9082a2e566cf53ad60dd56babc2bd8aa0623448da796e883044b4e7` | Alternate desktop wallpaper candidate 01 | Present; decodes as JPEG; baseline match. Original preserved. |
| `Assest/Wallpaper/02.jpeg` | JPEG | 1344x756 | 398821 | `4dac84691074c726220ae7942b6c353d1983fea545e28ca62b4419f0337461c6` | Alternate desktop wallpaper candidate 02 | Present; decodes as JPEG; baseline match. Original preserved. |
| `Assest/Wallpaper/03.jpeg` | JPEG | 1344x756 | 459291 | `c84285e68ead0406907430e4930ae7003f0a7e950d925b484f98f1b6cc642be9` | Alternate desktop wallpaper candidate 03 | Present; decodes as JPEG; baseline match. Original preserved. |
| `Assest/Wallpaper/04.jpeg` | JPEG | 1344x756 | 489843 | `03f9dc3a735931a34df657831126157f20736b880b185a30669af2f9ac7586d4` | Alternate desktop wallpaper candidate 04 | Present; decodes as JPEG; baseline match. Original preserved. |
| `Assest/Wallpaper/Default.jpeg` | JPEG | 1344x756 | 225243 | `8c959fd022f80bba24beabcfcf5d4946d0636d1c4191e1364383ffa3b83a9363` | Default desktop wallpaper candidate | Present; decodes as JPEG; baseline match. Original preserved. |

## Non-files and removed references

- `mark.png` — **does not exist** in `Assest/`. The legacy `main Design system.md` asset table listed it; the active specification now notes that it is missing (OQ-019). Do not assume it exists.
- No other files exist under `Assest/` (no hidden files, no additional icon sizes, no archives).

## Change rule

Any new asset or derived file is a separate approved change: add it to this manifest and `tests/fixtures/asset_manifest.json` with format, dimensions, byte size, SHA-256, usage, and validation status. Never replace an original.
