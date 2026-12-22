# Project history

These milestones link to the commits that introduced each capability.
See the [roadmap](../ROADMAP.md) for current limits and planned work.

1. [Reusable pools and ordered maps](https://github.com/alexvresearch/rattle-parallel/commit/242a049fab14173e6da3e096a4dd36fba7e6195c) introduced the slice API.
2. [Balanced partition bounds](https://github.com/alexvresearch/rattle-parallel/commit/ad5e06a78d9f608d2f009467193aec2ae8aefc33) and [ordered concatenation](https://github.com/alexvresearch/rattle-parallel/commit/61f06f5b522fb06ae68749f38df88a67a505ca93) added the first two proof targets.
3. [Parallel final merging](https://github.com/alexvresearch/rattle-parallel/commit/c75533ce840c1939cf59ac587db2022adad08092), [fused iterators](https://github.com/alexvresearch/rattle-parallel/commit/7daf353eb001cdaf0b2661b0f76c386e99aa9857) and [nested joins](https://github.com/alexvresearch/rattle-parallel/commit/0d469227c0e999f7571e28866809ea4c4149c7b9) expanded the execution model.
4. [Indexed failures](https://github.com/alexvresearch/rattle-parallel/commit/ef715f7542504d3ec0bc36c71261058a89a55c5b), [zip and search](https://github.com/alexvresearch/rattle-parallel/commit/8a0ab67bef48a1c8e523c668808662949797deef) and [prefix scans](https://github.com/alexvresearch/rattle-parallel/commit/b1bcf01e1eb9f3382bdaeff7c2accbe2f384e9b5) added ordered operations.
5. [Integer ranges](https://github.com/alexvresearch/rattle-parallel/commit/4ecd3b913e4c6c0df269720d638c997fda83e51c) and [owned maps and expansion](https://github.com/alexvresearch/rattle-parallel/commit/bdc8acc4648831130b90acfa141ba81290cf8b4e) added new input and output shapes.
6. [The Rayon comparison](https://github.com/alexvresearch/rattle-parallel/commit/19b506e439aba1ff73f316bc6e9504000ff70780) measured two input distributions at one, two and four workers.
7. [Apache 2.0](https://github.com/alexvresearch/rattle-parallel/commit/39ade3ad307bf4672760c7c62452647917ffc012) became the library's license.
8. [Reusable output buffers](https://github.com/alexvresearch/rattle-parallel/commit/de9da4d6e3e18b424c800f2371b1c375282ea634) let callers overwrite existing slices with results from one or two inputs.
9. [Cooperative search](https://github.com/alexvresearch/rattle-parallel/commit/a227411ca5cb69ab22c0c8c815255501aead767b) lets workers skip unnecessary searches after another worker reports a match.
10. [Multiple input sizes](https://github.com/alexvresearch/rattle-parallel/commit/c2e80f61e320aa3be29ab6dc2e2f1cd6a18bf767) let one benchmark run compare workloads from small batches to large arrays.
11. [Search bounds](https://github.com/alexvresearch/rattle-parallel/commit/92298939780b81c8eba0a40415d64da9e050b7b6) and [vector replacement](https://github.com/alexvresearch/rattle-parallel/commit/a6f5c8bc41cd635805add3759a2a6e23c7e9d497) extended the proofs to search blocks, reverse indexing and gathering into a populated vector.
12. [Reusable filtered collections](https://github.com/alexvresearch/rattle-parallel/commit/0f58fa29ce0d50e188d5cef60f854566dfb4d16d) let callers reuse the same vector across batches with different numbers of matches.
13. [Search benchmarks](https://github.com/alexvresearch/rattle-parallel/commit/88bdd0c6751a9d49a7cbc9140ee0b0f7e8bb4491) added a comparison with the earlier search implementation and separate counts of predicate calls.
14. [Direct serial search](https://github.com/alexvresearch/rattle-parallel/commit/098a03ee6ae5ca395c544414a362cf9119913c14) removed the cooperative loop from unsplit searches. The [follow-up measurements](../benches/serial.md) cover both misses and early hits.
15. [Reverse block traversal](https://github.com/alexvresearch/rattle-parallel/commit/bde2eee626402b04e278f9aedcd862117410b03c) and [separate search loops](https://github.com/alexvresearch/rattle-parallel/commit/1a5846e7da2bd1399fe7a1394e394d43a33a997c) reduced the cost of parallel reverse misses. The [experiments](../benches/traversal.md) compare traversal, cutoff reads and partition counts.
16. [Plain Rattle and full proofs](https://github.com/alexvresearch/rattle-parallel/releases/tag/v0.2.0) moved the library off the Rust dialect and proved the public target.

See the [full commit history](https://github.com/alexvresearch/rattle-parallel/commits/main/).
