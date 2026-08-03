# Llama 3.1 license — compliance gaps on the published HuggingFace repos

Your recollection was **correct**: the Llama 3.1 Community License requires derivative model
names to *begin with* "Llama". Verified against three independent copies of the license text
(canonical GitHub, the `meta-llama/Llama-3.1-8B` model card, and a public mirror) — the
operative clauses are character-identical across all three.

But the naming issue is **not the most serious problem**. Read the license tag item first.

## Affected repos

| Repo | Contents | License tag | Contains Meta weights? |
|---|---|---|---|
| `David33706/Osuda_llama_unsloth_v1` | Full merged 8B weights (`pytorch_model-0000{1..4}-of-00004.bin`) | `apache-2.0` ❌ | yes |
| `David33706/Osuda_llama_unsloth_v1_gguf` | Full F16 GGUF (~16 GB) | `apache-2.0` ❌ | yes |
| `David33706/Osuda_llama_unsloth_v1_Lora_adapters` | `adapter_model.safetensors`, `adapter_config.json`, tokenizer only | `apache-2.0` ❌ | **no** |

All three carry the wrong license tag (verified directly against the HF API on the public
adapter repo, and via card metadata on the other two).

## Gaps

### 1. License tag is wrong — most serious

Both weight repos are tagged **`license: apache-2.0`**. The base model
(`unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit`) is correctly tagged `license: llama3.1`.

You cannot relicense a Llama 3.1 derivative under Apache 2.0. §1.a grants a limited license
only, and §5(a) reserves trademark rights. This is almost certainly inherited from Unsloth's
auto-generated model card template rather than deliberate.

**Fix:** change the YAML front-matter to `license: llama3.1` in all repos. One-line edit.

### 2. Model name does not begin with "Llama"

§1.b.i, verbatim:

> If you use the Llama Materials or any outputs or results of the Llama Materials to create,
> train, fine tune, or otherwise improve an AI model, which is distributed or made available,
> you shall also include "Llama" at the beginning of any such AI model name.

`Osuda_llama_unsloth_v1` begins with `Osuda`. Non-compliant.

Note §5(a) grants use of the "Llama" mark *solely* as required to comply with that sentence —
so `_llama_` mid-name is outside the granted scope rather than partial credit.

**Fix:** rename to e.g. `Llama-3.1-8B-Osuda-v1`. HuggingFace **auto-redirects** the old URL and
preserves download counts and likes (verified empirically: Meta's own
`meta-llama/Meta-Llama-3.1-8B` → `meta-llama/Llama-3.1-8B` returns HTTP 307). Caveat: the
redirect is HTTP-level and some pinned client code does not follow it — update the model id in
`Osuda_testing.ipynb` and `Running_Osuda.ipynb` explicitly.

### 3. Missing "Built with Llama"

§1.b.i(B) requires it displayed prominently on "a related website, user interface, blogpost,
about page, or product documentation". A model card qualifies. Note the Llama 3.1 wording is
exactly `Built with Llama` — "Built with Meta Llama 3" was the Llama 3 phrasing.

### 4. Missing Agreement copy and `Notice` file

§1.b.i(A) — ship a copy of the Agreement. §1.b.iii — include a `Notice` file containing
exactly:

```
Llama 3.1 is licensed under the Llama 3.1 Community License, Copyright © Meta Platforms, Inc. All Rights Reserved.
```

### 5. Acceptable Use Policy

§1.b.iv incorporates the [AUP](https://llama.meta.com/llama3_1/use-policy) by reference. It
binds you automatically; shipping the Agreement carries the reference with it.

### Not applicable

The 700M-monthly-active-users clause (§2) exists to force hyperscale competitors to negotiate
separately. Irrelevant to an individual researcher.

## Adapter-only publishing

You already have an adapter repo. Publishing **only** the adapter is the cleaner option:
`adapter_model.safetensors` + `adapter_config.json` contain low-rank deltas, not Meta's
weights, so §1.b.iii (Notice, triggered by distributing "Llama Materials") is arguably not
triggered.

**However — the naming requirement still applies.** Its trigger is *use*, not redistribution:
"If you **use** the Llama Materials … to … fine tune … an AI model, which is distributed or made
available". An adapter is such a model. Publishing adapters only does not escape the `Llama`
prefix.

⚠️ This adapter distinction is a reading of the license text. No official Meta ruling on
adapters was found. Community practice is to tag adapters `license: llama3.1` and include
attribution anyway — cheap, and removes the question.

## Recommended sequence

1. Change `license: apache-2.0` → `license: llama3.1` on all three repos. *(Do this first — it
   is the actual violation, and it is a one-line edit.)*
2. Add "Built with Llama" to each model card.
3. Add `LICENSE` (full Agreement) and `Notice` files.
4. Rename the repos to a `Llama`-prefixed name. Pick the final name before executing: renaming
   twice leaves a redirect chain.
5. Update the model ids in `Osuda_testing.ipynb` (cell 6) and `Running_Osuda.ipynb`.

Steps 1–3 are non-destructive edits. Step 4 is reversible in principle but messy to undo.

**Confidence:** high on items 1–5 and the naming rule (license quoted directly from three
matching sources; redirect behaviour empirically verified). Moderate on the adapter-obligation
reading, which is flagged inline above.
