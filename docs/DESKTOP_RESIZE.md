# Desktop resize — pilot

The modern Tk theme uses a rounded image element with ten-pixel nine-slice borders.
In the original 24×24 image, the interior is just 4×4 pixels. Tk's native
[implementation](https://github.com/tcltk/tk/blob/core-8-6-branch/generic/ttk/ttkImage.c)
fills large destinations by repeatedly invoking `Tk_RedrawImage` for those
tiles. Resizing wide card backgrounds therefore triggers many small draws.
This is a concrete redraw inefficiency, not proof that it is the sole
cause of a particular physical PC's slowdown.

The candidate uses 96×40 flat-centre images for controls, 128×64 for large
cards, the same 10px edge / 9px corner geometry, palette and ttk class bindings,
and sets the element's requested width/height explicitly to the original
24 pixels. No scanning logic, search options, output, settings, or active
scan state is changed.

For a reproducible comparison, run `tools/resize_benchmark.py` from the
candidate checkout against both a450b4ea303874c85bcb3f7b84ee75e0d84c0635
and the candidate. The driver opens the actual Local Radar Tk window,
without network or personal data, performs 73 geometry changes per repeat,
three repeats per Turkish/English and idle/1,000-log-line scenario, and
records median, p95, max wall time plus per-widget geometry. Comparison
requires exact same requested and actual native widget sizes/positions.
Absolute wall milliseconds on shared CI are informational, not a physical
machine acceptance test.

Real hardware performance, especially Windows DPI/scaling and the currently
running scanner's workload, remains separate from this isolated QA.


## First run and separately identified compact-window issue

[Run 52718168345](https://github.com/cisey/local-radar/actions/runs/52718168345),
Linux real Tk on Xvfb, exact tile-only candidate
`1584ade7120a721d27142febaad531ae52a30b92`:

| Scenario | 219 baseline steps median | 219 candidate steps median | baseline / candidate p95 |
|---|---:|---:|---:|
| TR idle | 259.024 ms | 6.554 ms | 321.532 / 8.266 ms |
| TR 1,000 lines | 255.019 ms | 6.572 ms | 330.254 / 8.287 ms |
| EN idle | 249.817 ms | 6.482 ms | 309.495 / 7.742 ms |
| EN 1,000 lines | 255.527 ms | 6.863 ms | 326.453 / 8.121 ms |

All compared widget geometry matched base exactly. The four 10×10 corner
pixel and transparency comparisons also passed. The existing full suite
failed on the subtitle label at 780px in both languages under Linux's
font substitution (TR width 404 vs required 424; EN 361 vs 375).
This was not caused by the tile change, because base and candidate geometry
were identical. The subtitle is therefore shortened, without removing the
three operations it advertises. The next apples-to-apples benchmark uses the
candidate's compact subtitle for both revisions; full UI tests use each
candidate's real entry point and retain all original assertions.


[Second run 52719353515](https://github.com/cisey/local-radar/actions/runs/52719353515)
on exact `bcb15820060e1edf0d4eb7dc9aae86ade7b8107e` reproduced the improvement
and exact matching geometry with the equivalent compact subtitle on both
revisions:

| Scenario | base median | candidate median |
|---|---:|---:|
| TR idle | 257.771 ms | 7.350 ms |
| TR 1,000 lines | 252.989 ms | 7.945 ms |
| EN idle | 249.433 ms | 7.542 ms |
| EN 1,000 lines | 252.091 ms | 8.437 ms |

The compact subtitle now fits. The existing Linux compact-layout assertions
then reach further checkbox clipping in TR options (width 252 vs requested
278) and EN categories (179 vs 191). Base and candidate native geometry
matched exactly, proving these are not introduced by the image tile change.
Those original assertions remain unmodified, and a broader Linux typography
and layout pass is a separate open issue, not concealed as a test pass.

The initial Windows baseline was still executing the 876-step scenario
during these Linux results. To fit the CI time budget, the Windows driver
now measures 50 steps for each of the four scenarios (13 different widths
across the same 780–1356px range, expanded and compressed, two repeats).
Linux retains 219 steps per scenario. Each completed scenario prints
its timing immediately. Full GUI assertions are not reduced.


## Release gate

Version 2.0.4 keeps the tested tile implementation unchanged. It also shortens
overflowing category/option labels and narrows the three small numeric input
fields so the custom-search input remains usable at 780 px. No category,
parameter or operation is removed. The test now also requires the custom-search
field to be at least 110 px wide at all tested sizes. Windows path assertions
resolve both sides to actual canonical paths (long names and 8.3 aliases are
the same location); the output-directory containment and exact approved-file
assertions remain required. The Windows job reproduces the original two tests
on the pre-fix revision before testing the candidate.

For the release regression comparison, both old-theme and optimized-theme
windows use the same current GUI, so deliberate compact-layout changes do
not contaminate the timing or exact geometry comparison. The original
200-step Windows and 876-step Linux measurements on d7768ee remain the
primary measured evidence; the release build repeats a smaller same-range
measurement with unmodified full GUI and functional test assertions.
