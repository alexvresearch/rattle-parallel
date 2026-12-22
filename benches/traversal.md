# Why reverse misses slowed down

A reverse search for an absent value must visit every item. In the
[earlier search](serial.md), each worker converted every rank counted
from the right into an index counted from the left. The compiled inner
loop also checked that index against the slice length before each read.

The [new loop](../src/indexed.rt) converts **one block at a time**.
For example, with 1,000 items, ranks 64 through 127 correspond to the
slice `input[872..936]`. The worker walks it from index 935 to 872. If it
finds a match at 900, it publishes rank 99. Other workers can skip
blocks that cannot beat that rank. The returned index is still 900.

## Which change mattered?

The first experiment varied one part of the loop at a time on one million
pseudorandom `u64` values. Times are **microseconds per reverse miss**,
reported as median (minimum–maximum) over 12 rounds. Lower is faster.

| Search loop | 2 workers | 4 workers |
| --- | ---: | ---: |
| Original cooperative loop | 337.315 (328.252–382.544) | 236.231 (222.751–267.709) |
| Omit cutoff loads | 327.190 (316.293–358.169) | 231.459 (222.960–240.751) |
| One partition per worker | 344.147 (326.627–389.002) | 327.522 (310.335–612.545) |
| Descending indices per block | 222.106 (194.709–245.335) | 144.251 (141.418–164.126) |
| Direct slice traversal per block | 207.626 (198.960–226.459) | 154.105 (140.710–163.376) |

Removing the shared cutoff read left overlapping ranges. Giving each
worker just one partition slowed the four-worker run. The two variants
that chose the direction once per block and walked backward had much
lower times. Their ranges overlap each other. The implementation uses
the slice variant so the loop can borrow each value directly.

The [change](https://github.com/alexvresearch/rattle-parallel/commit/bde2eee626402b04e278f9aedcd862117410b03c)
keeps the 64-item bound and the existing scheduling policy. The
[search tests](../tests/search.rt) check for missing or repeated visits
on uneven partitions and exercise hits around the block boundaries.

## What happened with one worker?

The first implementation sped up partitioned searches but slowed down
the one-worker case, even though the serial code was unchanged. A second
experiment compared the two changes in the same ten rounds. Units and
input are the same as above.

| Search loop | 1 worker | 2 workers | 4 workers |
| --- | ---: | ---: | ---: |
| Before (`1f0f36f`) | 196.042 (192.417–207.668) | 337.710 (322.293–348.710) | 241.084 (233.293–263.834) |
| Block traversal (`a83d2ec`) | 320.627 (313.710–339.835) | 203.376 (191.917–223.876) | 150.230 (144.668–183.209) |
| Separate loops (`1a5846e`) | 198.292 (190.917–216.918) | 200.876 (196.334–216.917) | 150.250 (145.459–160.918) |
| Rayon | 557.878 (545.169–582.544) | 304.418 (294.959–326.376) | 214.564 (161.292–257.793) |

[Compiling the two loops separately](https://github.com/alexvresearch/rattle-parallel/commit/1a5846e7da2bd1399fe7a1394e394d43a33a997c)
restored the earlier serial timing range while retaining the parallel
improvement. The release binary contains separate functions for serial
and partitioned search. These results show sensitivity to compiler
inlining on this toolchain. They do not isolate the cost of an individual
machine instruction.

## How to read the measurements

These experiments use the [search worker](search.rt) and the same seed
(42), CPU mask (4–7) and release settings as the [Rayon comparison](README.md).
They ran in Linux x86-64 Docker under Rosetta on an Apple M4 Pro. Each
round started a fresh process for each variant and reversed the order
from the previous round. Each process ran a warmup and seven timed searches.
The tables summarize the per-process medians.

The driver checked every answer, then ran one separate counted search for
each configuration. Every counted miss made exactly one million predicate
calls. The [data](block-experiments.json) include the configurations,
executable hashes and per-process samples. `rayon_rev` uses the same
binary as Rayon with [reversed traversal](search.md#comparing-last-match-traversal).
The [standard protocol](protocol.md#timing-boundaries) times one sample
per process, so compare values within each experiment.
