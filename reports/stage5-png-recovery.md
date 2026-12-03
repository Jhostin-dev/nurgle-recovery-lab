# PNG recovery - Stage 5

## Scope and method

This change addresses one narrow case: a PNG has its standard 13-byte IHDR payload at the mandated offset, but its length/type framing and stored IHDR CRC are damaged. The parser may now use the fixed layout only when the decoded parameters are supported and within existing decoded-size limits. The IHDR CRC remains marked invalid in evidence. The rebuilt PNG is **not** called complete and `full_pixel_content` remains false when this CRC is invalid, even if zlib and the scanline count validate. Impossible or over-limit dimensions are rejected without producing an image.

Only synthetic fixtures and isolated damaged copies were used. Inputs were not overwritten. No PDF or ZIP implementation was changed. The existing PNG limits remain 64 MiB input, 32 MiB chunk and 64 MiB decoded image data.

## Diagnosis

The recovery path depends on both a trustworthy image geometry (IHDR) and an intact enough DEFLATE stream. A CRC-valid IDAT boundary alone does not restore damaged compressed data.

- In the inspected `derived-png-large.png` `low` trial 3, the parser still found IDAT at offset 33, but the corrupted IHDR encoded width `0x000046a0` instead of `0x000000a0`, and the compressed stream prefix had damage. No complete scanline could be verified, so no image candidate was emitted. A plausible-but-wrong dimension is not sufficient to claim pixel recovery.
- In `extreme` trial 1, all first 64 bytes differed from the reference, removing the signature and the full IHDR/initial IDAT framing. The parser found no CRC-valid chunk and returned no candidate. Without authenticated dimensions, reconstructing pixels would require guessing; none were invented.
- The same general failure is expected when corruption hits the zlib header/early DEFLATE state or damages bytes across every independently framed IDAT region. PNG CRCs detect damage but do not contain redundancy to reverse arbitrary overwritten bytes.

## Focused regression evidence

Two tests cover the new behavior. One damages IHDR length, type and CRC while leaving its 13-byte body and image stream usable; recovery emits a structurally valid rebuilt candidate, verifies the zlib checksum and two decoded rows, but explicitly flags IHDR CRC invalid and geometry unverified. The second gives the fixed-layout IHDR impossible dimensions and confirms that no artifact is created. Both verify the source remains unchanged.

The focused case proves a bounded rescue path against the prior parser behavior, which rejected an unverified fixed-layout IHDR. It is a targeted synthetic case, not evidence of broad matrix improvement. The candidate's structure is checked by the project's PNG validator; no separate PNG viewer/validator was installed or used in this run.

## Paired matrix v4 comparison

Run: `experiments/runs/stage5-png-matrix-20261203-v1`.

The 378-trial matrix reuses the prior references and seeds, and its comparator checks the v4 and current damaged-file SHA-256 values. All **378/378** damaged files matched; within the PNG subset, **72/72** matched. Across the 72 paired PNG trials, no opening, readability, usefulness, structure, fidelity or whole-file SHA-256 outcome changed. This experiment therefore found **no aggregate PNG gain** from this edge-case improvement. It also shows why the targeted test and broad random matrix must be reported separately: this exact IHDR damage pattern was not represented in a way that changed a matrix outcome.

For context, the six per-profile PNG entries for `derived-png-medium.png` and `derived-png-large.png` each had 0% candidate/open/readable/useful/structural success in this run; the tiny `sample.png` low profile had one successful trial out of three. The multi-IDAT fixture also had no successful trials in any listed profile. The detailed CSVs preserve per-trial results rather than hiding them behind aggregate rates.

## Reproduction and artifacts

The preserved run files include the manifest, trial matrix, profile summary, failure diagnostics, and paired v4 comparison CSVs. Generated damaged/recovered binary copies remain excluded from Git and can be recreated from the existing reference fixtures.

From the repository root in PowerShell:

```powershell
$env:PYTHONPATH = "src"
python scripts/run_stage4_matrix.py --run-id stage5-png-matrix-20261203-v1 --trials 3 --seed-run-id stage4-20261203-v1 --reuse-new-references-from stage4-20261203-v1
python scripts/compare_stage5_v4.py --v5-run stage5-png-matrix-20261203-v1
python -m unittest discover -s tests -v
```

The matrix and comparator refuse to replace an existing run. Use a new run ID for a repeat. Runtime and traced-memory values are per-machine observations, not performance guarantees. The current test suite passed **53/53** on Python 3.11.18.

## Limits and next experiments

This change does not reconstruct arbitrary IHDR fields, inflate DEFLATE from unknown block boundaries, or infer image dimensions from visual/statistical patterns. If IDAT bytes are overwritten, the original compressed bits generally cannot be recovered from CRCs. A useful next experiment is to generate targeted, independently seeded cases for: (1) IHDR framing damage with intact body and IDAT; (2) one damaged IDAT among multiple independently CRC-valid IDAT chunks; and (3) zlib-prefix damage with later compressed bytes preserved. Measure exact recovered scanline bytes against references, keep geometry/stream confidence separate, and use an independent PNG decoder when one is already available.


## PNG profile measurements

The following values aggregate the 72 PNG trials (four synthetic references × three trials × six profiles). Success means the benchmark's open/readable/useful/structural predicates all passed; they are listed separately to keep the metrics distinct. Median intact percentage is measured against the original bytes. Time and traced peak memory are medians from the per-trial measurements.

| Profile | Open | Readable | Useful | Structural | Median bytes intact | Median time (s) | Median traced peak (bytes) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| low | 1/12 | 1/12 | 1/12 | 1/12 | 90.67% | 0.004747 | 1,033,607 |
| extreme | 0/12 | 0/12 | 0/12 | 0/12 | 52.10% | 0.004206 | 709,703 |
| manual-005 | 0/12 | 0/12 | 0/12 | 0/12 | 95.19% | 0.004410 | 938,424 |
| manual-025 | 0/12 | 0/12 | 0/12 | 0/12 | 78.17% | 0.004469 | 941,787 |
| manual-090 | 0/12 | 0/12 | 0/12 | 0/12 | 40.99% | 0.004174 | 721,269 |
| manual-100 | 0/12 | 0/12 | 0/12 | 0/12 | 37.07% | 0.003991 | 725,344 |

`low`'s single successful PNG trial was `sample.png`; the medium/large synthetic PNGs and the multi-IDAT fixture had zero successes in all listed profiles. The matrix does not contain an independent PNG validator, so these success rates use the project's bounded structural checks and benchmark readability criteria.
