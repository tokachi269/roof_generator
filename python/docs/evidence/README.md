# Evidence

| Area | Contents |
| --- | --- |
| `inputs/corpora/` | Four frozen outline sets used by tests and audit tools. Never regenerate them in place to make a changed algorithm pass. |
| `inputs/partition/` | Ten outlines used by the partition inspector and selection tests. |
| `inputs/user-images/` | Four screenshots supplied by the user. `python/tests/fixtures/user_roof_images_v1.json` approximates them. |
| `results/` | Only the figures that a research record shows. |

[catalog.json](catalog.json) holds the SHA-256 of every frozen input; `python python/check_docs.py` checks them.

Write measurements to the ignored `python/out/` and delete them once the conclusion
is recorded. Put the conclusion, not the raw output, in [the history](../history/README.md).
Results measured up to 1.5.0 are in Git tag `evidence-archive-2026-12-29`.
