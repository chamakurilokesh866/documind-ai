| model                          |       size |     params | backend    | threads |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | ------: | --------------: | -------------------: |
| llama 3B Q4_K - Medium         |   1.44 GiB |     2.53 B | CPU        |       4 |           pp128 |        166.05 ± 0.19 |
| llama 3B Q4_K - Medium         |   1.44 GiB |     2.53 B | CPU        |       4 |            tg64 |         14.87 ± 0.06 |
| qwen2 1.5B Q4_K - Medium       | 934.69 MiB |     1.54 B | CPU        |       4 |           pp128 |       271.16 ± 18.80 |
| qwen2 1.5B Q4_K - Medium       | 934.69 MiB |     1.54 B | CPU        |       4 |            tg64 |         22.28 ± 0.02 |
