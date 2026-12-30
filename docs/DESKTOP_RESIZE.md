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
