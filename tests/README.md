# tests/

`pytest -q tests` (or `make test`). Six tests:

- side normalisation and the end-zone grid, including the box-width bound;
- team labels that keep a women's side apart from the men's club of the same name;
- the short-vs-driven rule (`in_box`);
- the visible-area fraction on a polygon that covers the whole box;
- a regression test on one cached Euro 2024 match (Portugal v Czech Republic): corner counts, 360 counts, enum values,
  no duel/foul first contacts, second balls only on short corners, keepers present in the players table.

The regression test skips itself if the match is not in `data/interim/`; run `make euro2024` once first.
