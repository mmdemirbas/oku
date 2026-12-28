---
paths:
  - "kit/chrome.js"
  - "kit/renderer.js"
  - "tools/chart_capabilities.py"
  - "tools/figure_sweep/**"
  - "skill/references/figures.md"
---

# Figures

Each line is a rule in force and the test that holds it. Before changing what a line covers, read its
`why`; the text there has the failure and the measurement.


## Charts, diagrams, labels, legends, toolbars

- A Mermaid diagram gets its colour from the kit too, and the kit has to do the work. Held by `test_check_presentation.py`. [why](../../kit-rules/figures.md#a-mermaid-diagram-gets-its-colour-from-the-kit-too-and-the-k)
- A diagram is drawn in a document that has a layout, and waits for one. Held by `test_diagram_legibility.py`. [why](../../kit-rules/figures.md#a-diagram-is-drawn-in-a-document-that-has-a-layout-and-waits)
- What Mermaid measures with is what the page has to show. Held by `test_diagram_labels_fit.py`. [why](../../kit-rules/figures.md#what-mermaid-measures-with-is-what-the-page-has-to-show)
- Hand-drawn figures get their colour from the kit. Held by `test_the_kit_gives_a_hand_drawn_svg_somewhere_to_get_colour`. [why](../../kit-rules/figures.md#hand-drawn-figures-get-their-colour-from-the-kit)
- Every kit box that holds author text may be narrower than its longest word. Held by `test_narrow_no_sideways_scroll.py`. [why](../../kit-rules/figures.md#every-kit-box-that-holds-author-text-may-be-narrower-than-it)
- A mark the kit draws never gets a negative extent. Held by `test_chart_degenerate_payloads.py`. [why](../../kit-rules/figures.md#a-mark-the-kit-draws-never-gets-a-negative-extent)
- A figure that takes the pointer answers it, and the answer describes the picture. Held by `test_hover_shows_a_reading.py`. [why](../../kit-rules/figures.md#a-figure-that-takes-the-pointer-answers-it-and-the-answer-de)
- What the reading contains is the other half. [why](../../kit-rules/figures.md#what-the-reading-contains-is-the-other-half)
- Timeline is not step-flow, and the difference is the point. Held by `test_every_timeline_dot_sits_on_the_rail`. [why](../../kit-rules/figures.md#timeline-is-not-step-flow-and-the-difference-is-the-point)
- A figure says why, and what it is about. [why](../../kit-rules/figures.md#a-figure-says-why-and-what-it-is-about)
- Every figure is one system, and it is drawn at the size it is shown. [why](../../kit-rules/figures.md#every-figure-is-one-system-and-it-is-drawn-at-the-size-it-is)
- Colour is assigned by its job, and a status colour is a status. Held by `test_colour_contrast.py`. [why](../../kit-rules/figures.md#colour-is-assigned-by-its-job-and-a-status-colour-is-a-statu)
- The mark under the pointer comes forward, and one series is not a highlight. [why](../../kit-rules/figures.md#the-mark-under-the-pointer-comes-forward-and-one-series-is-n)
- A label's room is decided before its text is. [why](../../kit-rules/figures.md#a-label-s-room-is-decided-before-its-text-is)
- An axis label says its gridline's value, judged against the axis's own step. Held by `test_axis_ticks_say_their_value.py`. [why](../../kit-rules/figures.md#an-axis-label-says-its-gridline-s-value-judged-against-the-a)
- The figure prints compact labels; a reading says the value. Held by `test_readings_say_the_value.py`. [why](../../kit-rules/figures.md#the-figure-prints-compact-labels-a-reading-says-the-value)
- Text is measured, never counted. Held by `test_labels_do_not_collide.py`. [why](../../kit-rules/figures.md#text-is-measured-never-counted)
- A label that is cut is cut by the nearest box, not by the outermost one. [why](../../kit-rules/figures.md#a-label-that-is-cut-is-cut-by-the-nearest-box-not-by-the-out)
- Where a label stops is its neighbour's business, and only a measurement knows where that is. [why](../../kit-rules/figures.md#where-a-label-stops-is-its-neighbour-s-business-and-only-a-m)
- And the fit's safety margin is in screen pixels, so it has to scale with the drawing. Held by `test_labels_do_not_collide.py`. [why](../../kit-rules/figures.md#and-the-fit-s-safety-margin-is-in-screen-pixels-so-it-has-to)
- A legend is never drawn over the data it names. Held by `test_legend_never_covers_data.py`. [why](../../kit-rules/figures.md#a-legend-is-never-drawn-over-the-data-it-names)
- A test helper that lengthens every string breaks every reference. [why](../../kit-rules/figures.md#a-test-helper-that-lengthens-every-string-breaks-every-refer)
- A chart reading has two voices, and the payload names them. Held by `test_i18n_coverage.py`. [why](../../kit-rules/figures.md#a-chart-reading-has-two-voices-and-the-payload-names-them)
- A figure's toolbar stands on the card's edge, never on the figure. Held by `test_figure_controls_cover_no_text.py`. [why](../../kit-rules/figures.md#a-figure-s-toolbar-stands-on-the-card-s-edge-never-on-the-fi)
