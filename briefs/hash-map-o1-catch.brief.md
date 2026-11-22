---
id: hash-map-o1-catch
hook: Hash maps aren't O(1). Not really. Here's the catch.
cta: Follow for more
status: idea
broll_tags:
- array
- buckets
- code
- typing
- laptop
- data-structure
urls: []
---

## Talking points
- A hash function turns a key into a bucket index, which is why lookup is fast.
- Collisions: two keys can land in the same bucket, so the map handles them with chaining or probing.
- Worst case is O(n): if every key collides, it's just a slow list.
- Resizing doubles the table and rehashes everything, so inserts are O(1) amortised, not every single time.
- Java 8 turns crowded buckets into trees, so the worst case becomes O(log n).

## Script
Hash maps aren't O(1). Not really. Here's the catch. When you store a key, a hash function turns it into a number, and that number picks a bucket. Lookup jumps straight to the bucket. That's the fast part. But two different keys can land in the same bucket. That's a collision. Now the map has to search inside the bucket, and if every key collides, your hash map is just a slow list. That's O(n). There's a second catch: when the table fills up, it doubles in size and rehashes every single key. One insert suddenly does a lot of work. It averages out, which is why we call it amortised O(1). Java even turns crowded buckets into trees, so the worst case drops to O(log n). So: O(1) on average, not guaranteed. Follow for more.

## Shot notes
Medium close-up at a desk, laptop visible but out of focus behind you. High energy, a little challenging on the hook, then calm and clear through the explanation. Optional: hold up a hand with fingers as 'buckets' when you say 'collision'. An array graphic fits the buckets/collision section, so pause briefly after 'that's a collision'.
