import json, collections
from transformers import AutoTokenizer
toks = {"documind": AutoTokenizer.from_pretrained("/workspace/documind-gguf/fp16_model"),
        "sarvam1": AutoTokenizer.from_pretrained("/workspace/sarvam_compare/work/hf")}
items = [json.loads(l) for l in open("../bench.jsonl")]
texts = collections.defaultdict(list)
for it in items:
    texts[it["lang"]].append(it["user"])
    if it.get("ref"): texts[it["lang"]].append(it["ref"])
res = {}
for lang in sorted(texts):
    ts = texts[lang]
    native = not lang.endswith("-Latn") and lang not in ("en", "de")
    def words(t):
        ws = t.split()
        return sum(1 for w in ws if any(ord(c) > 0x24F for c in w)) if native else len(ws)
    W = sum(words(t) for t in ts); C = sum(len(t) for t in ts)
    row = {"n_texts": len(ts), "words_counted": W, "count_rule": "words containing a non-Latin letter" if native else "all whitespace words"}
    for name, tk in toks.items():
        n = sum(len(tk(t, add_special_tokens=False)["input_ids"]) for t in ts)
        row[name] = {"tokens_all": n, "tokens_per_word_all": round(n / sum(len(t.split()) for t in ts), 3)}
    res[lang] = row
# native-only: strip Latin words from native-language texts, then tokenize the remaining text
for lang in sorted(texts):
    if res[lang]["count_rule"].startswith("all"):
        for name in toks: res[lang][name]["tokens_per_word_native"] = res[lang][name]["tokens_per_word_all"]
        continue
    stripped = [" ".join(w for w in t.split() if any(ord(c) > 0x24F for c in w)) for t in texts[lang]]
    W = sum(len(s.split()) for s in stripped)
    for name, tk in toks.items():
        n = sum(len(tk(s, add_special_tokens=False)["input_ids"]) for s in stripped if s)
        res[lang][name]["tokens_native_only"] = n
        res[lang][name]["tokens_per_word_native"] = round(n / W, 3) if W else None
json.dump(res, open("tokenizer_compare.json", "w"), indent=1, ensure_ascii=False)
lines = ["| lang | texts | Documind tok/word (all) | Sarvam-1 tok/word (all) | Documind tok/word (native words only) | Sarvam-1 tok/word (native words only) |", "|---|---:|---:|---:|---:|---:|"]
for lang, v in res.items():
    lines.append(f"| {lang} | {v['n_texts']} | {v['documind']['tokens_per_word_all']} | {v['sarvam1']['tokens_per_word_all']} | {v['documind']['tokens_per_word_native']} | {v['sarvam1']['tokens_per_word_native']} |")
open("tokenizer_compare.md", "w").write("Tokenizer efficiency on bench items (prompts + references per language).\nFor native-script languages, 'native words only' drops Latin-script words (e.g. English instructions inside RAG/lang_switch prompts) before counting words and tokens.\n\n" + "\n".join(lines) + "\n")
print(open("tokenizer_compare.md").read())
