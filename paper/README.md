# paper/

- `draft.md` — the paper, written in Markdown so every number can be diffed against the pipeline outputs.
- `draft.pdf` — built from `draft.md` by `make paper` (pandoc + wkhtmltopdf). Rebuild after any edit to the Markdown.
- `figures/` — copies of the report figures the paper embeds (fig1 clusters, fig2a/b team signatures, fig3 dossier screenshot, figS1 corpus overview).
- `outline.md` — the section-by-section plan the draft was written from, with each figure mapped to its source file.
- `style.css` — print styling for the PDF.

To change a number, change the pipeline, rebuild the tables, then update the text. Never edit a number in the paper alone.
