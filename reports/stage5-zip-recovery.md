# Stage 5: ZIP recovery results

## Scope and method

All inputs were synthetic and kept under `experiments/runs/`. The historical Stage 4 run (`stage4-20261203-v1`) was read but not changed. The paired Stage 5 run (`stage5-20261203-v2`) used the same references, profile names, trial numbers, and derived seeds; the comparator confirmed identical damaged-file SHA-256 values for **378/378** paired trials.

The matrix uses the project's Python corruption simulator. It does not execute the organizer's C++ corruptor. A separate targeted probe emulates the old v4 signed-descriptor search; that baseline is explicitly an emulation, not a compiled historical executable.

## Paired v4/v5 matrix

The ZIP-only change improved outcomes for the `manual-005` profile (12 trials across two ZIP references):

| Measure | v4 | v5 | Change |
| --- | ---: | ---: | ---: |
| Opening success | 2/12 (16.67%) | 5/12 (41.67%) | +3 trials |
| Readable content | 2/12 (16.67%) | 6/12 (50.00%) | +4 trials |
| Semantically useful content | 2/12 (16.67%) | 6/12 (50.00%) | +4 trials |
| Structural integrity | 2/12 (16.67%) | 5/12 (41.67%) | +3 trials |

The extra readable result did not produce a normally opening, structurally complete archive. Recovered entry bytes passed ZIP CRC-32 and size checks, but CRC-32 is not a cryptographic authenticity proof. No whole-file SHA-256 match was observed. The other profiles and all non-ZIP formats had no measured change in this paired run. Higher damage levels still produced no useful ZIP recovery in this sample.

The affected references were `derived-zip-large.zip`, `derived-zip-medium.zip`, and `sample.zip`. The improvement came from inspecting surviving central-directory records when the EOCD was unavailable, then extracting only entries whose content matched the metadata's size and CRC-32. This salvages entries; it does not reconstruct a missing EOCD or restore the full ZIP container.

## Stored-entry descriptor probe

The focused probe generated 15 ZIPs (five payload sizes, three repetitions each), verified that the complete reference ZIP opened with Python's `zipfile`, and then removed the central directory and EOCD from the damaged copy.

| Payload size | v4 emulation | v5 exact payloads | v5 median time | v5 median traced peak |
| ---: | ---: | ---: | ---: | ---: |
| 0 B | 0/3 | 3/3 | 0.000576 s | 198,197 B |
| 64 B | 0/3 | 3/3 | 0.000525 s | 198,213 B |
| 4 KiB | 0/3 | 3/3 | 0.000535 s | 202,245 B |
| 64 KiB | 0/3 | 3/3 | 0.000648 s | 263,685 B |
| 1 MiB | 0/3 | 3/3 | 0.001362 s | 2,099,302 B |

Every v5 payload matched the synthetic source bytes exactly and passed the descriptor's size and CRC-32 checks. This exactness applies to the extracted entry content, not to the damaged archive as a whole.

The first implementation found the same payloads but used a byte-by-byte fallback scan. On the 1 MiB payload that took a median of 2.995971 s and used the same median traced peak of 2,099,302 B. Checking likely descriptor boundaries with C-level `bytes.find` before the bounded fallback reduced the measured median to 0.001362 s (about 2,200 times faster in this targeted run). These are local synthetic measurements, not a general performance guarantee.

## Validation and limitations

- The full unit suite passed: **48 tests**.
- Tests cover unsigned descriptors, incorrect CRC rejection, scan-budget enforcement, orphan central-record recovery, bad-CRC rejection, safe flattened output names, ZIP size limits, and independent archive listing when `tar`/libarchive is available.
- The independent ZIP validator test passed in this environment. The recovered entries in damaged archives are still not complete archives, so they should not be reported as a successful whole-archive open.
- ZIP64, multi-disk archives, encrypted entries, unsupported compression, oversized entries, and suspicious expansion ratios remain unsupported or rejected by the existing bounded path.
- Signatures inside damaged payloads can resemble central records. Candidate entries are accepted only after bounded metadata parsing and size/CRC-32 verification; warnings may still mention malformed signature-shaped data.
- The targeted v4 comparison is a code-path emulation. The upstream C++ executable was not used in these experiments.

## Reproduction

From the repository root with Python 3.11 or newer:

```powershell
$env:PYTHONPATH = "src"
python scripts/run_stage4_matrix.py --run-id stage5-20261203-v2 --trials 3 --seed-run-id stage4-20261203-v1 --reuse-new-references-from stage4-20261203-v1
python scripts/compare_stage5_v4.py --v5-run stage5-20261203-v2
python -m unittest discover -s tests -v
```

The run script refuses to reuse an existing run ID. To repeat, choose a new run ID and pass the Stage 4 run ID through `--seed-run-id` and `--reuse-new-references-from`.
