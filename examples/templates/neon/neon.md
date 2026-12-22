---
templates: [neon]
---

#>
> cover: True
> title: Caching a Rust workspace build on *CI*
> subtitle: Timings from 40 runs of one pipeline
> author: Henrike Vossberg
> date: Rust Hamburg meetup, 12 November 2024

#>
> parts: 3
> section: A build on a fresh *runner*

# Eleven minutes, by *stage*

```markdown tree
- What a build on an empty runner does
  - Resolving -> read the lockfile, update the registry index
  - Downloading -> 412 crates, most unchanged for weeks
  - Compiling -> every dependency, from scratch
  - Testing -> the full suite, even for a one-line docs change
```

# Work repeated on every *run*
## A fresh runner starts with an empty disk

### Network

- `cargo fetch` downloads the index and every crate again
- Docker layers are rebuilt when `COPY . .` comes before `cargo build`

### Disk

- A fresh runner has no `~/.cargo/registry` and no `target/`
- A cache keyed on the branch name misses on every new branch

# The cache step and the build *profile*
## The **first version** of both files

> grid : [["left", "right"]], hgap=0.4, width_ratios=[1.3, 1]

```yaml : title="ci.yml", region="left", fontsize=8.5
- uses: actions/cache@v4
  with:
    path: |
      ~/.cargo/registry
      target/
    key: ${{ hashFiles('Cargo.lock') }}
```

```toml : title="Cargo.toml", region="right", accent="green", fontsize=8.5
[profile.ci]
inherits = "dev"
incremental = false
debug = "line-tables-only"
```

#>
> section: Cache *keys*
> glow: bottom-left
> glow_color: aqua

# A key computed from the *inputs*

```python : title="cache_key.py", numbers=True
import hashlib
from pathlib import Path
def cache_key(inputs: list[Path], toolchain: str) -> str:
    digest = hashlib.sha256(toolchain.encode())
    for path in sorted(inputs):
        digest.update(path.read_bytes())  # content, not mtime
    return digest.hexdigest()[:16]
```

> vspace : 0.3

The test-result cache uses this key.

# Build minutes of 40 consecutive runs on main; the cache was enabled before run 11

> region : "content", anchor="center"
> add image : "figures/build_minutes.png", height="92%"

# Expected build time at hit rate *h*

> region : "content", anchor="center-left"

With a hit rate $h$, the expected build time is

> vspace : 0.5

$$
T = (1 - h) thin t_"miss" + h thin t_"hit"
$$

> vspace : 0.5

27 of the 30 cached runs were hits: $h = 0.9$. With 11 minutes for a miss and 2 for a hit, $T$ is **2.9 minutes**. Each further 0.05 of $h$ saves another 27 seconds per run.

#>
> section: Failure *modes*
> glow: top-right
> glow_color: neon.glow

# Ways a cache goes *wrong*

```markdown tree
- Stale outputs -> an input missing from the key
- Poisoned entries -> a flaky build whose output was stored
- Unbounded growth -> no eviction, and the storage bill grows
- Toolchain drift -> a new compiler reads old artifacts
```

# Minutes saved by each *cache*

> glow : "bottom-right", color="green"

| Cache | Keyed on | Saved on a hit |
|---|---|---:|
| Cargo registry | `Cargo.lock` | 1.2 min |
| `target/` | `Cargo.lock`, toolchain | 6.1 min |
| Docker layers | `Dockerfile`, `Cargo.lock` | 1.7 min |

The three add up to the 9 minutes between a miss and a hit. [[color="neon.muted", fontsize=9]]

# Summary

1. On a fresh runner most of the build is dependencies.
2. A cache key is a hash of content, never a branch name.
3. The toolchain version belongs in the key. Our first version left it out.
4. Entries are evicted on a schedule, and the hit rate has an alert.

> vspace : 0.4

Timings and the plotting script: `ci/timings/` in the repository. [[color="neon.muted"]]
