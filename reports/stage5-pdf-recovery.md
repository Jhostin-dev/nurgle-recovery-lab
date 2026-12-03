# Stage 5: conservative PDF text salvage

## Finding and change

The prior text extractor only inspected complete `BT . ET` regions. If the closing `ET` operator was corrupted, it dropped otherwise intact literal or hexadecimal text operands-even when the containing stream and its Flate checksum remained usable.

The updated parser tokenizes text-object boundaries while skipping comments, literal strings, hex strings, and PDF names. At end of stream, it salvages only operands followed by an explicit `Tj` or `TJ`, records an unterminated-object warning, and leaves the input untouched. Rebuilt PDFs are new layout reconstructions from recovered strings; they are not represented as the original PDF.

## Focused paired probe

Run `stage5-pdf-20261203-v3` contains 20 synthetic one-page PDFs: payload sizes of 12, 24, 40, 64, and 80 bytes, with four repetitions per size. The only damage is replacing the final `ET` operator with same-length bytes `XX`. Each complete reference was preserved, and each damaged file was written separately.

| Measure | Previous strict-region emulation | Updated recovery |
| --- | ---: | ---: |
| Text operand recovered | 0/20 | 20/20 |
| Exact payload bytes retained | 0/20 | 20/20 |
| Rebuilt PDF passed internal checks | n/a | 20/20 |
| Rebuilt PDF opened by Poppler `pdfinfo` | n/a | 20/20 |

The baseline emulates the former complete-`BT . ET` gate; it is not a separate historical executable. The exact comparison is limited to the deliberately damaged synthetic text operator. It does not show that the damaged source PDF itself opens or that the original PDF layout was recovered.

Median recovery time was **0.000942 s** and median traced peak memory was **9,753 bytes** across all 20 trials. Per-size medians ranged from 0.000857 to 0.000987 seconds. These measurements are local synthetic results, not a general performance guarantee.

## Paired v4 matrix

Run `stage5-pdf-matrix-20261203-v1` replayed the v4 references and seeds. Its comparator matched damaged-file SHA-256 for **378/378** trials. The change did not alter PDF opening, readability, usefulness, or structural-success rates in any profile in that broader matrix. One PDF trial gained recovered byte fidelity from **84.1379% to 86.1017%** (`derived-pdf-medium.pdf`, `manual-005`, trial 2). This shows a small measurable gain in the broad corruption matrix; the larger 20/20 result applies only to the targeted missing-`ET` case.

## Validation and limits

- Full test suite: **51 tests passed**.
- Six PDF-specific tests cover ordinary reconstruction, damaged object endings, explicit `Tj` requirements, text containing the characters `ET`, Flate streams, and independent `pdfinfo` opening.
- In this run environment, `pdfinfo` was available and opened every rebuilt probe. No external dependency was installed by the benchmark.
- Processing limits remain 32 MiB per PDF, 8 MiB per stream, and 32 MiB aggregate decoded streams.
- Flate decoding must reach a valid zlib end and stay within the existing output limit. The benchmark also includes a Flate unit test with a damaged `ET` operator.
- Indirect `/Length` references are not resolved. A stream with an indirect length and a missing `endstream` marker may remain unrecoverable. The parser scans objects rather than following the original xref graph, and it does not decode font CMaps or guarantee Unicode text mapping.
- No missing text is generated. CRC or SHA-256 equality of the whole PDF was not claimed.

## Reproduction

From the repository root with Python 3.11 or newer:

```powershell
$env:PYTHONPATH = "src"
python scripts/run_pdf_stage5_benchmark.py --run-id stage5-pdf-20261203-v3
python scripts/run_stage4_matrix.py --run-id stage5-pdf-matrix-20261203-v1 --trials 3 --seed-run-id stage4-20261203-v1 --reuse-new-references-from stage4-20261203-v1
python scripts/compare_stage5_v4.py --v5-run stage5-pdf-matrix-20261203-v1
python -m unittest discover -s tests -v
```

The benchmark scripts refuse to overwrite an existing run directory. Use a new run ID to repeat an experiment.
