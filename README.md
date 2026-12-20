# turkic-token-tax

[![test](https://github.com/alidoganerr/turkic-token-tax/actions/workflows/test.yml/badge.svg)](https://github.com/alidoganerr/turkic-token-tax/actions/workflows/test.yml)

Language models read and write text in tokens, and API prices, context windows and output speed all follow the token count. The same content takes more tokens in some languages than in English. This repo measures how many more for Turkish and the ten other Turkic languages in FLORES-200, on twelve open tokenizers.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/languages-dark.svg">
  <img src="results/languages-light.svg" alt="Extra tokens compared with English for 27 languages on the GPT-4o tokenizer, Turkic languages highlighted" width="720">
</picture>

## What the numbers say

A ratio of 1.43 means the text takes 43% more tokens than the same text in English. Cheaper here means fewer tokens. "General-purpose" means the eight tokenizers that were not built or extended for Turkish, so all but Kumru, Cosmos, Kanarya and Turkcell.

- Turkish is the cheapest Turkic language on seven of the eight general-purpose tokenizers, and ties with South Azerbaijani on DeepSeek-V3. On the GPT-4o tokenizer it takes 43% more tokens than English. The other ten take 58% to 152% more.
- The choice of tokenizer matters much more for the smaller languages than for Turkish. Across the eight general-purpose tokenizers Turkish stays between 1.36 and 2.04. Kazakh is 1.58 on GPT-4o and 3.80 on GPT-4, and Bashkir goes from 1.74 to 4.28.
- Of the general-purpose tokenizers, GPT-4o's is the cheapest for nine of the eleven languages. Gemma 3 is cheapest for Turkish, and ties with Mistral for South Azerbaijani.
- Uyghur, written in Arabic script, costs the most on every general-purpose tokenizer, between 2.5 and 5.2 times English.
- The three tokenizers trained from scratch on Turkish text, Kumru, Cosmos and Kanarya, bring Turkish well below English, between 0.57 and 0.63. Part of the reason is that they split English into many small pieces: 1.94 to 2.20 tokens per English word, against 1.22 to 1.27 for the general-purpose ones. To compare tokenizers with each other, compare the token counts in `results/results.json`, not the ratios.
- The same three help the Latin-script relatives. Crimean Tatar comes out close to English, and below it on Kanarya. Azerbaijani, Turkmen and Uzbek drop to 1.25 to 1.55. For Tatar, Bashkir, Kazakh and Kyrgyz, which use Cyrillic, they cost 2.8 to 4.5 times English, and Kumru is the most expensive tokenizer of all for them.
- Turkcell works differently. It keeps all 32,000 tokens of Mistral 7B and adds 16,351 Turkish ones. That brings Turkish level with English (1.03) while English stays at 1.41 tokens per word. The Cyrillic languages and Uyghur stay at 2.6 to 4.9 times English, and South Azerbaijani, written in Arabic script, costs more on it than on any other tokenizer (3.71).
- On the GPT-4o tokenizer Turkish costs about as much as Russian or Italian. Nine of the other ten Turkic languages are in the more expensive half of the 27 languages in the chart.

FLORES-200, Turkic language tokens divided by English tokens:

<!-- flores:start -->
| Language | GPT-4o | GPT-4 | Gemma 3 | Llama 3 | Qwen3 | DeepSeek-V3 | Mistral | GLM-4.6 | Kumru | Cosmos | Kanarya | Turkcell |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Turkish | 1.43 | 1.92 | 1.36 | 1.39 | 1.62 | 2.04 | 1.49 | 1.64 | 0.63 | 0.62 | 0.57 | 1.03 |
| Azerbaijani | 1.71 | 2.64 | 2.02 | 2.42 | 2.49 | 2.49 | 1.81 | 2.51 | 1.46 | 1.46 | 1.55 | 2.06 |
| South Azerbaijani | 1.85 | 3.34 | 1.77 | 1.92 | 2.62 | 2.05 | 1.77 | 2.16 | 3.03 | 2.65 | 2.61 | 3.71 |
| Turkmen | 1.67 | 2.41 | 2.06 | 2.15 | 2.20 | 2.33 | 2.08 | 2.17 | 1.46 | 1.48 | 1.33 | 1.95 |
| Crimean Tatar | 1.71 | 2.10 | 1.74 | 1.81 | 1.93 | 2.15 | 1.79 | 1.92 | 1.07 | 1.03 | 0.91 | 1.51 |
| Tatar | 1.75 | 3.75 | 2.00 | 3.12 | 2.88 | 2.50 | 2.11 | 3.09 | 4.45 | 3.38 | 2.82 | 2.59 |
| Bashkir | 1.74 | 4.28 | 2.32 | 3.69 | 3.14 | 2.96 | 2.58 | 3.71 | 4.50 | 3.60 | 3.03 | 3.00 |
| Kazakh | 1.58 | 3.80 | 2.04 | 3.09 | 3.02 | 2.66 | 2.05 | 3.11 | 4.36 | 3.35 | 2.78 | 2.61 |
| Kyrgyz | 1.67 | 3.52 | 1.94 | 2.91 | 2.76 | 2.59 | 2.18 | 2.83 | 4.47 | 3.30 | 2.75 | 2.55 |
| Uzbek | 1.78 | 2.17 | 1.91 | 2.12 | 2.15 | 2.13 | 1.82 | 2.14 | 1.42 | 1.39 | 1.25 | 1.93 |
| Uyghur | 2.52 | 5.19 | 2.89 | 4.42 | 3.73 | 3.78 | 4.13 | 4.57 | 3.84 | 3.74 | 4.04 | 4.86 |

Counted on 2026-12-20.
<!-- flores:end -->

The Universal Declaration of Human Rights gives a similar picture. Its ratios are higher on almost every tokenizer and language, usually by 0.1 to 0.4, and by more for Uyghur and the Cyrillic languages. Bashkir and South Azerbaijani have no complete translation there.

<!-- udhr:start -->
| Language | GPT-4o | GPT-4 | Gemma 3 | Llama 3 | Qwen3 | DeepSeek-V3 | Mistral | GLM-4.6 | Kumru | Cosmos | Kanarya | Turkcell |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Turkish | 1.48 | 2.00 | 1.44 | 1.44 | 1.70 | 2.08 | 1.59 | 1.71 | 0.57 | 0.57 | 0.51 | 0.98 |
| Azerbaijani | 1.68 | 2.81 | 2.12 | 2.59 | 2.64 | 2.59 | 1.86 | 2.69 | 1.53 | 1.52 | 1.61 | 2.14 |
| Turkmen | 1.85 | 2.77 | 2.31 | 2.42 | 2.55 | 2.66 | 2.37 | 2.52 | 1.54 | 1.56 | 1.40 | 2.08 |
| Crimean Tatar | 1.77 | 2.21 | 1.85 | 1.91 | 2.07 | 2.27 | 1.88 | 2.06 | 1.04 | 1.01 | 0.87 | 1.49 |
| Tatar | 1.84 | 4.09 | 2.19 | 3.47 | 3.18 | 2.72 | 2.31 | 3.45 | 4.59 | 3.47 | 2.87 | 2.74 |
| Kazakh | 1.71 | 4.51 | 2.34 | 3.69 | 3.55 | 3.08 | 2.37 | 3.78 | 4.73 | 3.66 | 3.04 | 2.92 |
| Kyrgyz | 1.84 | 4.08 | 2.28 | 3.40 | 3.24 | 3.06 | 2.55 | 3.26 | 5.13 | 3.67 | 3.09 | 2.90 |
| Uzbek | 2.00 | 2.57 | 2.18 | 2.53 | 2.46 | 2.41 | 1.99 | 2.54 | 1.52 | 1.57 | 1.38 | 2.11 |
| Uyghur | 2.91 | 6.30 | 3.30 | 5.33 | 4.49 | 4.45 | 5.01 | 5.55 | 4.37 | 4.25 | 4.54 | 5.43 |
<!-- udhr:end -->

For Turkish there is a third text, short everyday sentences from Tatoeba. On every general-purpose tokenizer they add fewer extra tokens than FLORES-200 or the declaration:

<!-- turkish:start -->
| Tokenizer | FLORES-200 | UDHR | Tatoeba | Tokens per Turkish word | Tokens per English word |
|---|---:|---:|---:|---:|---:|
| Kanarya | 0.57 | 0.51 | 0.58 | 1.57 | 2.20 |
| Cosmos | 0.62 | 0.57 | 0.63 | 1.49 | 1.94 |
| Kumru | 0.63 | 0.57 | 0.65 | 1.56 | 1.98 |
| Turkcell | 1.03 | 0.98 | 0.96 | 1.81 | 1.41 |
| Gemma 3 | 1.36 | 1.44 | 1.16 | 2.10 | 1.24 |
| Llama 3 | 1.39 | 1.44 | 1.24 | 2.14 | 1.24 |
| GPT-4o | 1.43 | 1.48 | 1.31 | 2.17 | 1.22 |
| Mistral | 1.49 | 1.59 | 1.39 | 2.35 | 1.27 |
| Qwen3 | 1.62 | 1.70 | 1.43 | 2.53 | 1.26 |
| GLM-4.6 | 1.64 | 1.71 | 1.45 | 2.53 | 1.24 |
| GPT-4 | 1.92 | 2.00 | 1.66 | 2.96 | 1.24 |
| DeepSeek-V3 | 2.04 | 2.08 | 1.75 | 3.12 | 1.23 |
<!-- turkish:end -->

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/turkish-dark.svg">
  <img src="results/turkish-light.svg" alt="Extra tokens for Turkish compared with English, by tokenizer" width="720">
</picture>

## Tokenizers

| Column | Tokenizer | Used by |
|---|---|---|
| GPT-4o | `o200k_base` from tiktoken | GPT-4o, GPT-4.1, o3, GPT-5 (tiktoken's model table) |
| GPT-4 | `cl100k_base` from tiktoken | GPT-4, GPT-3.5. Phi-4 gets exactly the same counts. |
| Gemma 3 | [unsloth/gemma-3-27b-it](https://huggingface.co/unsloth/gemma-3-27b-it) | Gemma 3 |
| Llama 3 | [unsloth/Llama-3.3-70B-Instruct](https://huggingface.co/unsloth/Llama-3.3-70B-Instruct) | Llama 3.3 |
| Qwen3 | [Qwen/Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) | Qwen3, and fine-tunes such as Trendyol-LLM-8B-T1, whose tokenizer file is identical |
| DeepSeek-V3 | [deepseek-ai/DeepSeek-V3](https://huggingface.co/deepseek-ai/DeepSeek-V3) | DeepSeek-V3 |
| Mistral | [unsloth/Mistral-Small-3.2-24B-Instruct-2506](https://huggingface.co/unsloth/Mistral-Small-3.2-24B-Instruct-2506) | Mistral Small 3.2 |
| GLM-4.6 | [zai-org/GLM-4.6](https://huggingface.co/zai-org/GLM-4.6) | GLM-4.6 |
| Kumru | [vngrs-ai/Kumru-2B](https://huggingface.co/vngrs-ai/Kumru-2B) | Kumru, a Turkish model by VNGRS |
| Cosmos | [ytu-ce-cosmos/turkish-gpt2-large](https://huggingface.co/ytu-ce-cosmos/turkish-gpt2-large) | Turkish GPT-2 by YTU COSMOS |
| Kanarya | [asafaya/kanarya-2b](https://huggingface.co/asafaya/kanarya-2b) | Kanarya-2B, a Turkish GPT-J model from the Turkish Data Depository project |
| Turkcell | [TURKCELL/Turkcell-LLM-7b-v1](https://huggingface.co/TURKCELL/Turkcell-LLM-7b-v1) | Turkcell-LLM-7b, Mistral 7B with Turkish tokens added to its vocabulary |

The Gemma, Llama and Mistral files come from the unsloth copies on Hugging Face, which can be downloaded without signing in. Claude and Gemini are not included: their tokenizers are not public and can only be counted through their APIs. All the tokenizers are listed in `models.json`. To add another open model, add a line with its Hugging Face repo; the repo needs a `tokenizer.json`. Fine-tunes usually keep the tokenizer of their base model, so check whether yours is already covered.

## Your own text

Put the same content in two files, the translation first:

```
python tokentax.py count example/tr.txt example/en.txt
```

```
                            tr.txt        en.txt     ratio
words                            4             6
GPT-4o                           9             7      1.29
GPT-4                           13             7      1.86
Gemma 3                          9             7      1.29
Llama 3                         10             7      1.43
...
```

With one file it prints only the counts. Tokenizers that can't run, such as one whose file hasn't been fetched yet, are listed as skipped.

## Running it

Python 3.10 or later.

```
pip install -r requirements.txt
python tokentax.py fetch     # test texts and tokenizer files into data/, about 150 MB to download, 300 MB on disk
python tokentax.py run       # writes results/results.json, about a minute
python tokentax.py report    # prints the tables, writes the charts
```

`report --readme` also puts the tables into this file.

## How it is measured

| Text | Kind | Languages | Sentences | English words |
|---|---|---|---:|---:|
| [FLORES-200](https://github.com/facebookresearch/flores/tree/main/flores200) devtest | news, travel guides, children's encyclopedia | 27 and English | 1,012 | 21,901 |
| [Universal Declaration of Human Rights](https://github.com/unicode-org/udhr) | legal text | 9 Turkic and English | 92 paragraphs | 1,747 |
| [Tatoeba](https://tatoeba.org/) English-Turkish | short everyday sentences, an evenly spaced sample | Turkish and English | 10,000 | 66,337 |

Sentences are joined with a space into running text, 50 at a time, and each piece is tokenized without special tokens. Padding and truncation are switched off even when the tokenizer file turns them on; Kanarya's file pads everything to 2,048 tokens. Japanese and Chinese are joined without the space. Counting sentence by sentence instead moves any Turkic ratio by at most 0.03. A word is anything between two spaces.

In FLORES-200 a piece is the same 50 sentences in every language, so a bootstrap can resample the 21 pieces to see how much the ratios depend on which sentences were picked. <!-- interval:start -->For Turkish the 95% interval is about ±0.04 on every tokenizer. It is wider for the languages with higher ratios, up to ±0.15 for Uyghur on GPT-4.<!-- interval:end --> This only covers the choice of sentences. A different kind of text moves the numbers more, as the declaration and Tatoeba show. The declaration has slightly different paragraph counts in each language, so its pieces don't line up and it gets no interval.

Things to keep in mind:

- FLORES-200 was written in English and translated into the other languages. Translated text can run a little longer than text written in the language. Tatoeba sentences were written in either language and translated into the other.
- The texts are prose. Code, chat and technical writing were not measured.
- Tokens per word can't be compared across languages. A Turkish word often carries suffixes that English writes as separate words, which is why Turkish has about a fifth fewer words for the same content.
- The ratio applies to text in that language, both what you send and what the model writes back. A system prompt in English costs the same whatever language the user writes in.
- This counts tokens. It says nothing about how well a model reads or writes these languages.

## Related work

[Petrov et al., 2023](https://arxiv.org/abs/2305.15425) measured the same effect across many languages and tokenizers, also on FLORES-200. [eyupcodes/turkish-token-tax](https://github.com/eyupcodes/turkish-token-tax) measures Turkish against English on FLORES-200 and other texts, with encoder tokenizers such as BERTurk and XLM-R.

## Data and license

The code is MIT. The test texts are not in this repo; `fetch` downloads them from their sources. FLORES-200 is CC BY-SA 4.0 and its authors ask that the test sentences not be republished as plain text. Tatoeba is CC BY 2.0 FR, taken from the [OPUS](https://opus.nlpl.eu/) release of April 2023. The declaration texts come from the Unicode UDHR project.
