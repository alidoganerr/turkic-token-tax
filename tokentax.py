"""How many more tokens do Turkish and the other Turkic languages take than English
for the same content?

    python tokentax.py fetch          download the test texts and tokenizer files
    python tokentax.py run            count tokens, write results/results.json
    python tokentax.py report         print the tables, write the charts
    python tokentax.py count tr.txt en.txt    the same question for your own text
"""

import argparse
import datetime
import json
import os
import random
import sys
import tarfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

__version__ = "0.1.0"

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
RESULTS = os.path.join(HERE, "results")

FLORES_URL = "https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz"
TATOEBA_URL = "https://object.pouta.csc.fi/OPUS-Tatoeba/v2023-04-12/moses/en-tr.txt.zip"
UDHR_URL = "https://raw.githubusercontent.com/unicode-org/udhr/main/data/udhr/udhr_%s.xml"
HF_URL = "https://huggingface.co/%s/resolve/main/tokenizer.json"

ENGLISH = "eng_Latn"
# FLORES-200 code -> name, grouped by branch: Oghuz, Kipchak, Karluk.
TURKIC = [
    ("tur_Latn", "Turkish"), ("azj_Latn", "Azerbaijani"), ("azb_Arab", "South Azerbaijani"),
    ("tuk_Latn", "Turkmen"), ("crh_Latn", "Crimean Tatar"), ("tat_Cyrl", "Tatar"),
    ("bak_Cyrl", "Bashkir"), ("kaz_Cyrl", "Kazakh"), ("kir_Cyrl", "Kyrgyz"),
    ("uzn_Latn", "Uzbek"), ("uig_Arab", "Uyghur"),
]
OTHERS = [
    ("deu_Latn", "German"), ("nld_Latn", "Dutch"), ("fra_Latn", "French"),
    ("spa_Latn", "Spanish"), ("por_Latn", "Portuguese"), ("ita_Latn", "Italian"),
    ("pol_Latn", "Polish"), ("rus_Cyrl", "Russian"), ("ell_Grek", "Greek"),
    ("fin_Latn", "Finnish"), ("hun_Latn", "Hungarian"), ("arb_Arab", "Arabic"),
    ("hin_Deva", "Hindi"), ("kor_Hang", "Korean"), ("jpn_Jpan", "Japanese"),
    ("zho_Hans", "Chinese"),
]
LANGUAGES = [(ENGLISH, "English")] + TURKIC + OTHERS
LANG_NAMES = dict(LANGUAGES)
# FLORES-200 code -> UDHR file. Bashkir and South Azerbaijani have no complete UDHR text.
UDHR_FILES = {
    ENGLISH: "eng", "tur_Latn": "tur", "azj_Latn": "azj_latn", "tuk_Latn": "tuk_latn",
    "crh_Latn": "crh", "tat_Cyrl": "tat", "kaz_Cyrl": "kaz", "kir_Cyrl": "kir",
    "uzn_Latn": "uzn_latn", "uig_Arab": "uig_arab",
}
CORPORA = [
    ("flores", "FLORES-200"),
    ("udhr", "UDHR"),
    ("tatoeba", "Tatoeba"),
]
TATOEBA_PAIRS = 10000
CHUNK = 50           # sentences per piece of text handed to a tokenizer
NO_SPACES = {"jpn_Jpan", "zho_Hans"}     # written without spaces between sentences


# Test texts

def download(url, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        return
    print("downloading %s" % url, file=sys.stderr)
    req = urllib.request.Request(url, headers={"User-Agent": "tokentax"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as f:
        while True:
            block = r.read(1 << 20)
            if not block:
                break
            f.write(block)
    os.replace(path + ".part", path)


def flores_path(code):
    return os.path.join(DATA, "flores200_dataset", "devtest", code + ".devtest")


def fetch(models):
    tar = os.path.join(DATA, "flores200.tar.gz")
    missing = {"flores200_dataset/devtest/%s.devtest" % code
               for code, _ in LANGUAGES if not os.path.exists(flores_path(code))}
    if missing:
        download(FLORES_URL, tar)
        with tarfile.open(tar) as t:
            for member in t.getmembers():
                name = member.name[2:] if member.name.startswith("./") else member.name
                if name in missing and member.isfile():
                    target = os.path.join(DATA, name)
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with t.extractfile(member) as src, open(target + ".part", "wb") as dst:
                        dst.write(src.read())
                    os.replace(target + ".part", target)
    zipped = os.path.join(DATA, "tatoeba-en-tr.zip")
    download(TATOEBA_URL, zipped)
    for side in ("en", "tr"):
        target = os.path.join(DATA, "tatoeba", "Tatoeba.en-tr.%s" % side)
        if not os.path.exists(target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zipfile.ZipFile(zipped) as z, open(target + ".part", "wb") as dst:
                dst.write(z.read("Tatoeba.en-tr.%s" % side))
            os.replace(target + ".part", target)
    for name in UDHR_FILES.values():
        download(UDHR_URL % name, os.path.join(DATA, "udhr", "udhr_%s.xml" % name))
    for m in models:
        if m["kind"] == "hf":
            download(HF_URL % m["source"], tokenizer_path(m["source"]))
        elif m["kind"] == "tiktoken":
            counter(m)      # tiktoken downloads and caches its encoding on first use


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f]


def flores(code):
    return read_lines(flores_path(code))


def tatoeba():
    """An evenly spaced sample of sentence pairs, the same one on every run."""
    en = read_lines(os.path.join(DATA, "tatoeba", "Tatoeba.en-tr.en"))
    tr = read_lines(os.path.join(DATA, "tatoeba", "Tatoeba.en-tr.tr"))
    pairs = [(e, t) for e, t in zip(en, tr) if e and t]
    step = max(1, len(pairs) // TATOEBA_PAIRS)
    picked = pairs[::step][:TATOEBA_PAIRS]
    return {ENGLISH: [e for e, _ in picked], "tur_Latn": [t for _, t in picked]}


def udhr(name):
    path = os.path.join(DATA, "udhr", "udhr_%s.xml" % name)
    out = []
    for el in ET.parse(path).getroot().iter():
        if el.tag.endswith("}title") or el.tag.endswith("}para"):
            text = " ".join("".join(el.itertext()).split())
            if text:
                out.append(text)
    if not out:
        raise ValueError("no text found in %s" % path)
    return out


def load_corpora():
    return {
        "flores": {code: flores(code) for code, _ in LANGUAGES},
        "udhr": {code: udhr(name) for code, name in UDHR_FILES.items()},
        "tatoeba": tatoeba(),
    }


def chunks(sentences, size=None, sep=" "):
    """Sentences joined into running text, a few dozen at a time."""
    size = size or CHUNK
    return [sep.join(sentences[k:k + size]) for k in range(0, len(sentences), size)]


def words(text):
    return len(text.split())


# Tokenizers

def load_models(path=None):
    with open(path or os.path.join(HERE, "models.json"), encoding="utf-8") as f:
        return json.load(f)


def tokenizer_path(source):
    return os.path.join(DATA, "tokenizers", source.replace("/", "__") + ".json")


class Unavailable(Exception):
    """This tokenizer can't be used here: a missing package, file or API key."""


def counter(model):
    """Return a function text -> number of tokens."""
    kind, source = model["kind"], model["source"]
    if kind == "tiktoken":
        try:
            import tiktoken
        except ImportError:
            raise Unavailable("pip install tiktoken")
        enc = tiktoken.get_encoding(source)
        return lambda text: len(enc.encode_ordinary(text))
    if kind == "hf":
        try:
            from tokenizers import Tokenizer
        except ImportError:
            raise Unavailable("pip install tokenizers")
        path = tokenizer_path(source)
        if not os.path.exists(path):
            raise Unavailable("run `python tokentax.py fetch` first")
        tok = Tokenizer.from_file(path)
        return lambda text: len(tok.encode(text, add_special_tokens=False).ids)
    if kind == "anthropic":
        if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
            raise Unavailable("set ANTHROPIC_API_KEY")
        try:
            import anthropic
        except ImportError:
            raise Unavailable("pip install anthropic")
        client = anthropic.Anthropic()

        def count_claude(text):
            resp = client.messages.count_tokens(
                model=source, messages=[{"role": "user", "content": text}])
            return resp.input_tokens
        return count_claude
    if kind == "gemini":
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise Unavailable("set GEMINI_API_KEY")
        url = "https://generativelanguage.googleapis.com/v1beta/models/%s:countTokens" % source

        def count_gemini(text):
            body = json.dumps({"contents": [{"parts": [{"text": text}]}]}).encode("utf-8")
            for attempt in range(6):
                req = urllib.request.Request(url, data=body, headers={
                    "Content-Type": "application/json", "x-goog-api-key": key})
                wait = min(60, 2 ** (attempt + 1))
                try:
                    with urllib.request.urlopen(req, timeout=120) as r:
                        return json.load(r)["totalTokens"]
                except urllib.error.HTTPError as exc:
                    if exc.code not in (429, 500, 503) or attempt == 5:
                        detail = exc.read().decode("utf-8", "replace")[:300]
                        raise RuntimeError("Gemini API %d: %s" % (exc.code, detail))
                    after = exc.headers.get("Retry-After", "")
                    wait = int(after) if after.isdigit() else wait
                except (urllib.error.URLError, TimeoutError):
                    if attempt == 5:
                        raise
                time.sleep(wait)
        return count_gemini
    raise ValueError("unknown tokenizer kind %r" % kind)


def first_line(exc):
    return (str(exc) or type(exc).__name__).splitlines()[0][:200]


def try_counter(model, log):
    """counter(), or None with a note on `log` when the tokenizer can't run here."""
    try:
        return counter(model)
    except Exception as exc:
        print("%-12s skipped (%s)" % (model["id"], first_line(exc)), file=log)
        return None


# Measuring

def measure(corpora, models, old=None, log=sys.stderr):
    """Count every text with every tokenizer. Tokenizers that can't run here keep
    the numbers they had in `old`, if those were counted on the same texts."""
    res = {
        "version": __version__,
        "chunk_sentences": CHUNK,
        "texts": {},
        "tokens": {},
        "counted_on": {},
    }
    pieces = {}
    for corpus, langs in corpora.items():
        res["texts"][corpus] = {}
        for code, sentences in langs.items():
            parts = chunks(sentences, sep="" if code in NO_SPACES else " ")
            pieces[corpus, code] = parts
            res["texts"][corpus][code] = {
                "sentences": len(sentences),
                "words": sum(words(p) for p in parts),
                "chars": sum(len(p) for p in parts),
            }
    if old and old.get("texts") == res["texts"] and old.get("chunk_sentences") == CHUNK:
        res["tokens"] = dict(old.get("tokens", {}))
        res["counted_on"] = dict(old.get("counted_on", {}))
    elif old and old.get("tokens"):
        print("the test texts changed since the last run, earlier numbers are dropped", file=log)
    today = datetime.date.today().isoformat()
    for m in models:
        count = try_counter(m, log)
        if count is None:
            continue
        print("%-12s counting" % m["id"], file=log)
        try:
            counted = {
                corpus: {code: [count(p) for p in pieces[corpus, code]] for code in langs}
                for corpus, langs in corpora.items()}
        except Exception as exc:       # an API error must not lose the other tokenizers
            print("%-12s failed: %s" % (m["id"], first_line(exc)), file=log)
            continue
        res["tokens"][m["id"]] = counted
        res["counted_on"][m["id"]] = today
    return res


def total(res, model, corpus, code):
    return sum(res["tokens"][model][corpus][code])


def ratio(res, model, corpus, code, base=ENGLISH):
    return total(res, model, corpus, code) / total(res, model, corpus, base)


def per_word(res, model, corpus, code):
    return total(res, model, corpus, code) / res["texts"][corpus][code]["words"]


def interval(res, model, corpus, code, rounds=2000, seed=0):
    """95% bootstrap interval of the ratio, resampling the pieces of a parallel
    corpus (piece k is the same sentences in both languages)."""
    a, b = res["tokens"][model][corpus][code], res["tokens"][model][corpus][ENGLISH]
    rng = random.Random(seed)
    n = len(a)
    values = []
    for _ in range(rounds):
        idx = [rng.randrange(n) for _ in range(n)]
        values.append(sum(a[i] for i in idx) / sum(b[i] for i in idx))
    values.sort()
    return values[int(0.025 * rounds)], values[int(0.975 * rounds) - 1]


# Report

def measured(res, models):
    return [m for m in models if m["id"] in res["tokens"]]


def table(header, rows):
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join(["---"] + ["---:"] * (len(header) - 1)) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def turkic_table(res, models, corpus):
    shown = measured(res, models)
    have = res["texts"][corpus]
    rows = [[name] + ["%.2f" % ratio(res, m["id"], corpus, code) for m in shown]
            for code, name in TURKIC if code in have]
    return table(["Language"] + [m["label"] for m in shown], rows)


def turkish_table(res, models):
    rows = []
    for m in sorted(measured(res, models), key=lambda m: ratio(res, m["id"], "flores", "tur_Latn")):
        rows.append([m["label"]]
                    + ["%.2f" % ratio(res, m["id"], c, "tur_Latn") for c, _ in CORPORA]
                    + ["%.2f" % per_word(res, m["id"], "flores", "tur_Latn"),
                       "%.2f" % per_word(res, m["id"], "flores", ENGLISH)])
    return table(["Tokenizer"] + [name for _, name in CORPORA]
                 + ["Tokens per Turkish word", "Tokens per English word"], rows)


def dates_line(res, models):
    dates = {res["counted_on"][m["id"]] for m in measured(res, models)}
    if len(dates) == 1:
        return "Counted on %s." % dates.pop()
    return "Counted on: " + ", ".join(
        "%s %s" % (m["label"], res["counted_on"][m["id"]]) for m in measured(res, models)) + "."


def blocks(res, models):
    """The pieces of README text that `report --readme` keeps up to date."""
    if not measured(res, models):
        raise ValueError("no results yet, run `python tokentax.py run` first")
    general = [m for m in measured(res, models) if not m.get("turkish_only")]
    general = general or measured(res, models)

    def widest(code):
        """The largest half-width of the 95% interval over the tokenizers, and where."""
        return max((abs(end - ratio(res, m["id"], "flores", code)), m["label"])
                   for m in general for end in interval(res, m["id"], "flores", code))

    turkish = widest("tur_Latn")[0]
    worst, code = max((widest(code), code) for code, _ in TURKIC)
    return {
        "flores": turkic_table(res, models, "flores") + "\n\n" + dates_line(res, models),
        "udhr": turkic_table(res, models, "udhr"),
        "turkish": turkish_table(res, models),
        "interval": "For Turkish the 95%% interval is about ±%.2f on every tokenizer. It is wider "
                    "for the languages with higher ratios, up to ±%.2f for %s on %s."
                    % (turkish, worst[0], LANG_NAMES[code], worst[1]),
    }


THEMES = {
    "light": {"text": "#191919", "muted": "#666666", "grid": "#e3e3e3", "bar": "#257de0",
              "quiet": "#b4b4b4"},
    "dark": {"text": "#efefef", "muted": "#9c9c9c", "grid": "#3a3a3a", "bar": "#338ced",
             "quiet": "#5e5e5e"},
}
FONT = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


def esc(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def percent(p):
    return "0%" if round(p) == 0 else "%+.0f%%" % p


def bar_chart(title, note, bars, theme, highlight=None):
    """Horizontal bars of 'extra tokens compared with English', in percent.
    bars: list of (label, percent). Labels in `highlight` get the colour, the
    rest are grey; with no highlight every bar is coloured. Returns SVG text."""
    c = THEMES[theme]
    width, left, right, top, row, thick = 720, 150, 64, 58, 26, 16
    plot = width - left - right
    top_value = max(10, max(p for _, p in bars))
    step = 25 if top_value <= 150 else 50
    axis_max = step * (int(top_value / step) + 1)
    low = min(0, min(p for _, p in bars))
    axis_min = -step * (int(-low / step) + 1) if low < 0 else 0
    height = top + row * len(bars) + 46

    def x(p):
        return left + plot * (p - axis_min) / (axis_max - axis_min)

    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" '
           'role="img" aria-label="%s" font-family="%s">'
           % (width, height, width, height, esc(title), FONT),
           '<text x="0" y="18" font-size="15" font-weight="600" fill="%s">%s</text>'
           % (c["text"], esc(title)),
           '<text x="0" y="38" font-size="12" fill="%s">%s</text>' % (c["muted"], esc(note))]
    for tick in range(axis_min, axis_max + 1, step):
        out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s" stroke-width="1"/>'
                   % (x(tick), top - 4, x(tick), top + row * len(bars), c["grid"]))
        out.append('<text x="%.1f" y="%d" font-size="11" text-anchor="middle" fill="%s">%s</text>'
                   % (x(tick), top + row * len(bars) + 16, c["muted"],
                      "same as English" if tick == 0 else "%+d%%" % tick))
    for k, (label, p) in enumerate(bars):
        y = top + row * k + (row - thick) / 2
        lit = highlight is None or label in highlight
        fill = c["bar"] if lit else c["quiet"]
        weight = ' font-weight="600"' if highlight and lit else ""
        out.append('<text x="%d" y="%.1f" font-size="12.5" text-anchor="end" fill="%s"%s>%s</text>'
                   % (left - 10, y + thick / 2 + 4.5, c["text"], weight, esc(label)))
        w = abs(x(p) - x(0))
        if w > 0:
            r = min(4, w)
            # square at the baseline, rounded at the data end; d is the direction of growth
            d = 1 if p > 0 else -1
            out.append('<path d="M%.1f %.1fh%.1fa%g %g 0 0 %d %g %gv%.1fa%g %g 0 0 %d %g %gh%.1fz" '
                       'fill="%s"><title>%s: %s</title></path>'
                       % (x(0), y, d * (w - r), r, r, p > 0, d * r, r, thick - 2 * r,
                          r, r, p > 0, -d * r, r, -d * (w - r), fill, esc(label), percent(p)))
        end, anchor = (x(p) + 6, "start") if p >= 0 else (x(p) - 6, "end")
        out.append('<text x="%.1f" y="%.1f" font-size="12" text-anchor="%s" fill="%s"%s>%s</text>'
                   % (end, y + thick / 2 + 4.5, anchor, c["text"], weight, percent(p)))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def write_charts(res, models, folder=None):
    folder = folder or RESULTS
    os.makedirs(folder, exist_ok=True)
    shown = measured(res, models)
    sentences = res["texts"]["flores"][ENGLISH]["sentences"]
    by_tok = sorted(((m["label"], 100 * (ratio(res, m["id"], "flores", "tur_Latn") - 1))
                     for m in shown), key=lambda b: -b[1])
    first = next((m for m in shown if m["id"] == "o200k"), shown[0])
    by_lang = sorted(((name, 100 * (ratio(res, first["id"], "flores", code) - 1))
                      for code, name in LANGUAGES if code != ENGLISH), key=lambda b: -b[1])
    turkic = {name for _, name in TURKIC}
    for theme in THEMES:
        with open(os.path.join(folder, "languages-%s.svg" % theme), "w", encoding="utf-8") as f:
            f.write(bar_chart("Extra tokens compared with English, %s tokenizer" % first["label"],
                              "The same %s FLORES-200 sentences in each language. "
                              "Turkic languages in colour." % format(sentences, ","),
                              by_lang, theme, highlight=turkic))
        with open(os.path.join(folder, "turkish-%s.svg" % theme), "w", encoding="utf-8") as f:
            f.write(bar_chart("Extra tokens for Turkish compared with English, by tokenizer",
                              "The same %s FLORES-200 sentences in Turkish and in English"
                              % format(sentences, ","), by_tok, theme))


def update_readme(parts, path=None):
    path = path or os.path.join(HERE, "README.md")
    with open(path, encoding="utf-8") as f:
        readme = f.read()
    for name, text in parts.items():
        start, end = "<!-- %s:start -->" % name, "<!-- %s:end -->" % name
        a, b = readme.find(start), readme.find(end)
        if a < 0 or b < a:
            raise ValueError("README has no %s markers" % name)
        inline = "\n" not in text
        sep = "" if inline else "\n"
        readme = readme[:a + len(start)] + sep + text + sep + readme[b:]
    with open(path, "w", encoding="utf-8") as f:
        f.write(readme)


def report_text(parts):
    return "\n".join([
        "Turkic language tokens divided by English tokens, FLORES-200:", "", parts["flores"], "",
        "The same on the Universal Declaration of Human Rights:", "", parts["udhr"], "",
        "Turkish on all three texts:", "", parts["turkish"], "",
        parts["interval"],
    ])


# Your own text

def count_files(paths, models, out=sys.stdout, log=sys.stderr):
    texts = []
    for p in paths:
        with open(p, encoding="utf-8-sig") as f:
            texts.append(" ".join(f.read().split()))
        if not texts[-1]:
            raise ValueError("%s is empty" % p)
    names = [os.path.basename(p) for p in paths]
    print("%-20s" % "" + "".join("%14s" % n[:13] for n in names)
          + ("%10s" % "ratio" if len(texts) == 2 else ""), file=out)
    print("%-20s" % "words" + "".join("%14d" % words(t) for t in texts), file=out)
    for m in models:
        count = try_counter(m, log)
        if count is None:
            continue
        try:
            n = [count(t) for t in texts]
        except Exception as exc:
            print("%-12s failed: %s" % (m["id"], first_line(exc)), file=log)
            continue
        line = "%-20s" % m["label"][:19] + "".join("%14d" % v for v in n)
        if len(n) == 2:
            line += "%10.2f" % (n[0] / n[1])
        print(line, file=out)


# Command line

def main(argv=None, out=sys.stdout):
    ap = argparse.ArgumentParser(prog="tokentax", description=__doc__.splitlines()[0])
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch", help="download the test texts and tokenizer files into data/")
    run = sub.add_parser("run", help="count tokens and write results/results.json")
    run.add_argument("--only", help="comma separated tokenizer ids; the rest keep their numbers")
    rep = sub.add_parser("report", help="print the tables and write the charts")
    rep.add_argument("--readme", action="store_true", help="also put the tables into README.md")
    cnt = sub.add_parser("count", help="count tokens in your own text")
    cnt.add_argument("files", nargs="+", metavar="FILE",
                     help="one text file, or two with the same content (ratio = first / second)")
    args = ap.parse_args(argv)

    models = load_models()
    path = os.path.join(RESULTS, "results.json")
    try:
        if args.cmd == "fetch":
            fetch(models)
        elif args.cmd == "run":
            chosen = models
            if args.only:
                ids = [i.strip() for i in args.only.split(",")]
                unknown = [i for i in ids if i not in [m["id"] for m in models]]
                if unknown:
                    ap.error("unknown tokenizer id: %s" % ", ".join(unknown))
                chosen = [m for m in models if m["id"] in ids]
            old = None
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    old = json.load(f)
            res = measure(load_corpora(), chosen, old)
            os.makedirs(RESULTS, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(res, f, ensure_ascii=False, indent=1)
                f.write("\n")
        elif args.cmd == "report":
            if not os.path.exists(path):
                raise ValueError("no results yet, run `python tokentax.py run` first")
            with open(path, encoding="utf-8") as f:
                res = json.load(f)
            parts = blocks(res, models)
            write_charts(res, models)
            if args.readme:
                update_readme(parts)
            print(report_text(parts), file=out)
        else:
            if len(args.files) > 2:
                ap.error("give one or two files")
            count_files(args.files, models, out)
    except FileNotFoundError as exc:
        hint = " (run `python tokentax.py fetch` first)" if DATA in str(exc) else ""
        print("error: %s%s" % (exc, hint), file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, Unavailable, tarfile.TarError,
            zipfile.BadZipFile) as exc:
        print("error: %s" % first_line(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
