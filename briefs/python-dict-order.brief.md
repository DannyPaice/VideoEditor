---
id: python-dict-order
hook: Python dicts remember insertion order, and the reason is a memory trick.
cta: Follow for more
status: idea
broll_tags:
- python
- code
- dictionary
- memory
- terminal
- typing
urls: []
---

## Talking points
- Before 3.6, dict iteration order looked random.
- The compact dict splits storage in two: a small array of indices, plus a dense array of entries in the order they were added.
- That uses less memory and makes iteration faster.
- Insertion order was a CPython implementation detail in 3.6 and became a language guarantee in 3.7.

## Script
Python dicts remember insertion order, and the reason is a memory trick. Old dicts were one big sparse table: lots of empty slots, and iterating gave you keys in whatever order the hashes landed. Then CPython split the dict in two. A tiny array of indices does the hashing, and a separate, dense array stores the actual entries in the order you added them. Lookups go hash, index, entry. Because the entries array has no gaps, the dict uses way less memory and loops faster. Insertion order was basically a free side effect. In 3.6 it was an implementation detail; in 3.7 Python made it a language guarantee. So the feature everyone loves came from a memory optimisation. Follow for more.

## Shot notes
Same desk setup, relaxed and conversational, like explaining a fun fact to a coworker. Good candidate for a code or flow graphic showing hash -> index -> entry. If you screen-record, a short clip of a dict printing in insertion order in a terminal works well as b-roll.
