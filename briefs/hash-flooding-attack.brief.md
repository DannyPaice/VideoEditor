---
id: hash-flooding-attack
hook: Run hash of 'hello' in Python twice and you'll get two different numbers. That's
  on purpose.
cta: Follow for more
status: idea
broll_tags:
- server
- security
- terminal
- python
- code
- attack
urls: []
---

## Talking points
- The 2011 hash-flooding attack: crafted request parameters that all collide.
- Every insert becomes a bucket scan, so n inserts cost O(n squared) and one request could pin a CPU.
- The fix is randomised hashing with a secret per-process seed, on by default since Python 3.3.
- Python 3.4 moved to SipHash for strings; set PYTHONHASHSEED when you need reproducible results.

## Script
Run hash of "hello" in Python twice, in two separate runs, and you'll get two different numbers. That's on purpose. Back in 2011, researchers showed you could freeze a web server with one request. Servers dumped form parameters straight into a hash map. So attackers sent thousands of keys crafted to land in the same bucket. Every insert had to scan the whole bucket first. That's O(n squared), and one request could pin a CPU for ages. The fix: randomise the hash. Python now mixes in a secret seed that changes every time the process starts, so attackers can't predict collisions. That's why your hashes change between runs. Need them stable for testing? Set PYTHONHASHSEED. Follow for more.

## Shot notes
Open with a quick terminal screen recording (or an overlay) of print(hash('hello')) giving two different numbers across two runs, then cut to you on camera for the story. Slightly dramatic tone for the 2011 attack, then matter-of-fact for the fix. Server-room or dark-terminal b-roll suits the attack section.
