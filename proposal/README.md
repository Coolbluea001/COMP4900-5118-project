# Proposal

`p6a-proposal-revised.tex` is our original ACM-format proposal (`sigconf.tex` in the earlier
rherz48/COMP4900-5118-project repo), revised on Nov 10 to answer the instructor's eight questions:
what counts as a corner, where an outcome chain ends, delivery classes, competitions and corners per
team, exit criteria, team-profile reliability and validation. It stays at two pages.

| File | What it is |
|---|---|
| `p6a-proposal-revised.tex` | The proposal source (ACM `acmart`, `sigconf, nonacm`). |
| `sports-references.bib` | References (StatsBomb open data). |
| `p6a-proposal-revised.pdf` | The compiled proposal. |
| `acmart.cls`, `ACM-Reference-Format.bst` | ACM class and bibliography style, official v2.19, so it compiles without Overleaf. |

Build with `make proposal`, or upload the `.tex` and `.bib` to Overleaf, which has `acmart` built in.
The committed PDF uses Latin Modern because the Libertine fonts were not installed on the machine that built
it. Overleaf uses Libertine, which sets a little tighter, so the proposal should stay within two pages there
too; check the page count after compiling.
