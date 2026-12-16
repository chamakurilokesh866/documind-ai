Tokenizer efficiency on bench items (prompts + references per language).
For native-script languages, 'native words only' drops Latin-script words (e.g. English instructions inside RAG/lang_switch prompts) before counting words and tokens.

| lang | texts | Documind tok/word (all) | Sarvam-1 tok/word (all) | Documind tok/word (native words only) | Sarvam-1 tok/word (native words only) |
|---|---:|---:|---:|---:|---:|
| bn | 31 | 5.383 | 1.798 | 7.153 | 1.756 |
| bn-Latn | 4 | 2.25 | 2.875 | 2.25 | 2.875 |
| de | 20 | 1.836 | 2.795 | 1.836 | 2.795 |
| en | 93 | 1.382 | 1.625 | 1.382 | 1.625 |
| gu | 47 | 6.935 | 2.091 | 8.266 | 2.062 |
| gu-Latn | 4 | 2.632 | 3.0 | 2.632 | 3.0 |
| hi | 45 | 2.338 | 1.63 | 4.743 | 1.354 |
| hi-Latn | 9 | 1.764 | 2.028 | 1.764 | 2.028 |
| kn | 11 | 2.333 | 1.835 | 11.636 | 3.091 |
| kn-Latn | 4 | 3.25 | 4.125 | 3.25 | 4.125 |
| ml | 23 | 6.876 | 2.23 | 11.809 | 2.649 |
| ml-Latn | 4 | 3.5 | 3.875 | 3.5 | 3.875 |
| mr | 49 | 4.65 | 2.021 | 6.209 | 2.074 |
| mr-Latn | 8 | 3.373 | 4.108 | 3.373 | 4.108 |
| pa | 33 | 6.202 | 1.623 | 7.171 | 1.466 |
| ta | 49 | 6.049 | 2.301 | 9.322 | 2.562 |
| ta-Latn | 26 | 3.47 | 4.171 | 3.47 | 4.171 |
| te | 75 | 5.612 | 2.089 | 11.173 | 2.481 |
| te-Latn | 38 | 2.919 | 3.668 | 2.919 | 3.668 |
| ur | 30 | 3.138 | 8.384 | 3.152 | 8.486 |
