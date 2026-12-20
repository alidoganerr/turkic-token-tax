import contextlib
import io
import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import tokentax as tt

MODELS = [
    {"id": "words", "label": "Words", "kind": "fake", "source": "w"},
    {"id": "chars", "label": "Chars", "kind": "fake", "source": "c"},
]
LANGS = [("eng_Latn", "English"), ("tur_Latn", "Turkish"), ("kaz_Cyrl", "Kazakh"),
         ("deu_Latn", "German")]
CORPORA = {
    "flores": {"eng_Latn": ["one two three", "four five"], "tur_Latn": ["bir iki", "üç"],
               "kaz_Cyrl": ["бір екі үш төрт бес", "алты"],
               "deu_Latn": ["eins zwei drei vier", "fünf sechs"]},
    "udhr": {"eng_Latn": ["all human beings"], "tur_Latn": ["bütün insanlar"]},
    "tatoeba": {"eng_Latn": ["hello there"], "tur_Latn": ["merhaba"]},
}


def fake_counter(model):
    if model["source"] == "w":
        return lambda text: len(text.split())
    if model["source"] == "c":
        return len
    if model["source"] == "broken":
        def boom(text):
            raise RuntimeError()
        return boom
    if model["source"] == "bad file":
        raise ValueError("expected value at line 1 column 1")
    raise tt.Unavailable("not installed")


def measure(models=MODELS, old=None, corpora=CORPORA):
    with mock.patch.object(tt, "counter", fake_counter), mock.patch.object(tt, "CHUNK", 1):
        return tt.measure(corpora, models, old, log=io.StringIO())


@contextlib.contextmanager
def small_languages():
    with mock.patch.object(tt, "LANGUAGES", LANGS), \
            mock.patch.object(tt, "LANG_NAMES", dict(LANGS)), \
            mock.patch.object(tt, "TURKIC", LANGS[1:3]):
        yield


class TextTest(unittest.TestCase):
    def test_chunks(self):
        self.assertEqual(tt.chunks(["a", "b", "c"], size=2), ["a b", "c"])
        self.assertEqual(tt.chunks(["一", "二"], size=2, sep=""), ["一二"])
        self.assertEqual(tt.chunks([]), [])

    def test_words(self):
        self.assertEqual(tt.words("Siparişimi iade  etmek istiyorum"), 4)

    def test_udhr(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "udhr"))
            with open(os.path.join(d, "udhr", "udhr_tur.xml"), "w", encoding="utf-8") as f:
                f.write("<udhr xmlns='http://efele.net/udhr'><title>Beyanname</title>"
                        "<article><title>Madde 1</title><para>Bütün insanlar\n   hür doğar.</para>"
                        "<orderedlist><listitem><para>İlk</para></listitem></orderedlist>"
                        "</article></udhr>")
            with open(os.path.join(d, "udhr", "udhr_x.xml"), "w", encoding="utf-8") as f:
                f.write("<udhr><para>no namespace</para></udhr>")
            with mock.patch.object(tt, "DATA", d):
                self.assertEqual(tt.udhr("tur"),
                                 ["Beyanname", "Madde 1", "Bütün insanlar hür doğar.", "İlk"])
                with self.assertRaises(ValueError):
                    tt.udhr("x")

    def test_tatoeba_sample(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "tatoeba"))
            for side in ("en", "tr"):
                with open(os.path.join(d, "tatoeba", "Tatoeba.en-tr.%s" % side), "w",
                          encoding="utf-8") as f:
                    for k in range(100):
                        # every 7th Turkish line is missing; those pairs are left out
                        f.write("" if side == "tr" and k % 7 == 0 else "%s %d " % (side, k))
                        f.write("\n")
            with mock.patch.object(tt, "DATA", d), mock.patch.object(tt, "TATOEBA_PAIRS", 10):
                got = tt.tatoeba()
            self.assertEqual(len(got["eng_Latn"]), 10)
            self.assertEqual(got["eng_Latn"][0], "en 1")
            self.assertEqual([e.split()[1] for e in got["eng_Latn"]],
                             [t.split()[1] for t in got["tur_Latn"]])


class MeasureTest(unittest.TestCase):
    def test_counts_and_ratios(self):
        res = measure()
        self.assertEqual(res["texts"]["flores"]["eng_Latn"],
                         {"sentences": 2, "words": 5, "chars": 22})
        self.assertEqual(res["tokens"]["words"]["flores"]["eng_Latn"], [3, 2])
        self.assertAlmostEqual(tt.ratio(res, "words", "flores", "tur_Latn"), 0.6)
        self.assertAlmostEqual(tt.ratio(res, "words", "flores", "deu_Latn"), 1.2)
        self.assertAlmostEqual(tt.per_word(res, "chars", "flores", "tur_Latn"), 9 / 3)

    def test_no_spaces_between_sentences(self):
        corpora = {"flores": {"eng_Latn": ["a b", "c"], "jpn_Jpan": ["一", "二"]}}
        with mock.patch.object(tt, "counter", fake_counter):
            res = tt.measure(corpora, MODELS[1:], log=io.StringIO())
        self.assertEqual(res["texts"]["flores"]["jpn_Jpan"]["chars"], 2)
        self.assertEqual(res["texts"]["flores"]["eng_Latn"]["chars"], 5)

    def test_unavailable_keeps_old_numbers(self):
        old = measure()
        old["tokens"]["kept"] = {"flores": {"eng_Latn": [10], "tur_Latn": [14]}}
        old["counted_on"]["kept"] = "2026-01-01"
        extra = MODELS + [{"id": "kept", "label": "Kept", "kind": "fake", "source": "none"},
                          {"id": "new", "label": "New", "kind": "fake", "source": "none"}]
        res = measure(extra, old)
        self.assertEqual(res["tokens"]["kept"]["flores"]["tur_Latn"], [14])
        self.assertEqual(res["counted_on"]["kept"], "2026-01-01")
        self.assertNotIn("new", res["tokens"])

    def test_old_numbers_on_other_texts_are_dropped(self):
        old = measure()
        changed = dict(CORPORA, tatoeba={"eng_Latn": ["hi"], "tur_Latn": ["selam"]})
        res = measure(MODELS[:1], old, corpora=changed)
        self.assertEqual(list(res["tokens"]), ["words"])

    def test_failing_tokenizer_does_not_lose_the_rest(self):
        bad = [{"id": "bad", "label": "Bad", "kind": "fake", "source": "broken"},
               {"id": "file", "label": "File", "kind": "fake", "source": "bad file"}]
        res = measure(bad + MODELS)
        self.assertEqual(sorted(res["tokens"]), ["chars", "words"])

    def test_interval(self):
        res = measure()
        lo, hi = tt.interval(res, "words", "flores", "tur_Latn")
        self.assertLessEqual(lo, tt.ratio(res, "words", "flores", "tur_Latn"))
        self.assertLessEqual(lo, hi)
        self.assertEqual((lo, hi), tt.interval(res, "words", "flores", "tur_Latn"))

    def test_hf_tokenizer_file(self):
        try:
            from tokenizers import Tokenizer, models, pre_tokenizers
        except ImportError:
            self.skipTest("tokenizers is not installed")
        with tempfile.TemporaryDirectory() as d:
            tok = Tokenizer(models.WordLevel({"[UNK]": 0, "ev": 1}, unk_token="[UNK]"))
            tok.pre_tokenizer = pre_tokenizers.Whitespace()
            path = os.path.join(d, "tok.json")
            tok.save(path)
            with mock.patch.object(tt, "tokenizer_path", lambda source: path):
                count = tt.counter({"kind": "hf", "source": "x/y"})
            self.assertEqual(count("ev ev araba"), 3)

    def test_file_padding_is_ignored(self):
        # some tokenizer.json files ship with padding or truncation turned on,
        # which would pad every piece to a fixed length or cut it short
        try:
            from tokenizers import Tokenizer, models, pre_tokenizers
        except ImportError:
            self.skipTest("tokenizers is not installed")
        with tempfile.TemporaryDirectory() as d:
            tok = Tokenizer(models.WordLevel({"[UNK]": 0, "ev": 1}, unk_token="[UNK]"))
            tok.pre_tokenizer = pre_tokenizers.Whitespace()
            path = os.path.join(d, "tok.json")
            tok.save(path)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            # written the way Kanarya's tokenizer.json has them
            data["padding"] = {"strategy": {"Fixed": 64}, "direction": "Right", "pad_to_multiple_of": None,
                               "pad_id": 0, "pad_type_id": 0, "pad_token": "[UNK]"}
            data["truncation"] = {"direction": "Right", "max_length": 2, "strategy": "LongestFirst",
                                  "stride": 0}
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            with mock.patch.object(tt, "tokenizer_path", lambda source: path):
                count = tt.counter({"kind": "hf", "source": "x/y"})
            self.assertEqual(count("ev ev araba"), 3)

    def test_missing_pieces(self):
        try:
            import tokenizers  # noqa: F401
        except ImportError:
            self.skipTest("tokenizers is not installed")
        with mock.patch.object(tt, "DATA", "/nonexistent"):
            with self.assertRaises(tt.Unavailable):
                tt.counter({"kind": "hf", "source": "x/y"})
        with self.assertRaises(ValueError):
            tt.counter({"kind": "other", "source": "m"})


class ReportTest(unittest.TestCase):
    def test_tables(self):
        res = measure()
        with small_languages():
            flores = tt.turkic_table(res, MODELS, "flores").splitlines()
            udhr = tt.turkic_table(res, MODELS, "udhr").splitlines()
        self.assertEqual(flores[0], "| Language | Words | Chars |")
        self.assertEqual(flores[2:], ["| Turkish | 0.60 | 0.41 |", "| Kazakh | 1.20 | 1.05 |"])
        self.assertEqual(udhr[2:], ["| Turkish | 0.67 | 0.88 |"])
        turkish = tt.turkish_table(res, MODELS).splitlines()
        self.assertEqual(turkish[0], "| Tokenizer | FLORES-200 | UDHR | Tatoeba "
                                     "| Tokens per Turkish word | Tokens per English word |")
        # lowest FLORES ratio first: chars 9/22 = 0.41, words 0.60
        self.assertEqual(turkish[2], "| Chars | 0.41 | 0.88 | 0.64 | 3.00 | 4.40 |")

    def test_dates(self):
        res = measure()
        self.assertTrue(tt.dates_line(res, MODELS).startswith("Counted on 2"))
        res["counted_on"]["chars"] = "2026-01-01"
        self.assertIn("Chars 2026-01-01", tt.dates_line(res, MODELS))

    def test_unmeasured_models_are_left_out(self):
        res = measure()
        extra = MODELS + [{"id": "new", "label": "New", "kind": "fake", "source": "none"}]
        with small_languages():
            self.assertNotIn("New", tt.turkic_table(res, extra, "flores"))
        with self.assertRaises(ValueError):
            tt.blocks({"tokens": {}}, MODELS)

    def test_chart_is_valid_svg(self):
        svg = tt.bar_chart('A & "B"', "note", [("Up", 43.2), ("Down", -37.0), ("Zero", 0.2)],
                           "dark", highlight={"Up"})
        root = ET.fromstring(svg)
        ns = "{http://www.w3.org/2000/svg}"
        self.assertEqual(len(root.findall(ns + "path")), 3)
        texts = [t.text for t in root.findall(ns + "text")]
        for wanted in ('A & "B"', "Up", "+43%", "-37%", "0%", "same as English", "-50%"):
            self.assertIn(wanted, texts)

    def test_readme_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "README.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write("top\n<!-- a:start -->\nold\n<!-- a:end -->\nmid "
                        "<!-- b:start -->1<!-- b:end --> end\n")
            tt.update_readme({"a": "new\ntable", "b": "2"}, path)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), "top\n<!-- a:start -->\nnew\ntable\n<!-- a:end -->\n"
                                           "mid <!-- b:start -->2<!-- b:end --> end\n")
            with open(path, "w", encoding="utf-8") as f:
                f.write("<!-- a:end --> <!-- a:start -->")
            with self.assertRaises(ValueError):
                tt.update_readme({"a": "x"}, path)


class CliTest(unittest.TestCase):
    def count(self, *texts):
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for k, text in enumerate(texts):
                paths.append(os.path.join(d, "%d.txt" % k))
                with open(paths[-1], "w", encoding="utf-8") as f:
                    f.write(text)
            out = io.StringIO()
            with mock.patch.object(tt, "counter", fake_counter), \
                    mock.patch.object(tt, "load_models", lambda: MODELS), \
                    contextlib.redirect_stderr(io.StringIO()):
                code = tt.main(["count"] + paths, out)
        return code, out.getvalue().splitlines()

    def test_count_two_files(self):
        code, lines = self.count("\ufeffbir iki\nüç", "one two three four")
        self.assertEqual(code, 0)
        self.assertEqual(lines[1].split(), ["words", "3", "4"])
        self.assertEqual(lines[2].split(), ["Words", "3", "4", "0.75"])

    def test_count_one_file(self):
        code, lines = self.count("bir iki")
        self.assertEqual(code, 0)
        self.assertEqual(lines[2].split(), ["Words", "2"])

    def test_count_empty_file(self):
        code, lines = self.count("  \n", "one")
        self.assertEqual(code, 2)

    def test_report_from_saved_results(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "results.json"), "w", encoding="utf-8") as f:
                json.dump(measure(), f)
            readme = os.path.join(d, "README.md")
            with open(readme, "w", encoding="utf-8") as f:
                f.write("".join("<!-- %s:start --><!-- %s:end -->\n" % (n, n)
                                for n in ("flores", "udhr", "turkish", "interval")))
            out = io.StringIO()
            with mock.patch.object(tt, "RESULTS", d), mock.patch.object(tt, "HERE", d), \
                    mock.patch.object(tt, "load_models", lambda: MODELS), small_languages():
                self.assertEqual(tt.main(["report", "--readme"], out), 0)
                self.assertEqual(sorted(n for n in os.listdir(d) if n.endswith(".svg")),
                                 ["languages-dark.svg", "languages-light.svg",
                                  "turkish-dark.svg", "turkish-light.svg"])
            with open(readme, encoding="utf-8") as f:
                self.assertIn("| Turkish | 0.60 | 0.41 |", f.read())
        self.assertIn("| Kazakh | 1.20 | 1.05 |", out.getvalue())

    def test_missing_results(self):
        with mock.patch.object(tt, "RESULTS", "/nonexistent"), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(tt.main(["report"], io.StringIO()), 2)
        self.assertIn("run `python tokentax.py run` first", err.getvalue())

    def test_bad_arguments(self):
        for argv in (["count", "a", "b", "c"], ["run", "--only", "nope"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                tt.main(argv, io.StringIO())

    def test_shipped_files_agree(self):
        models = tt.load_models()
        ids = [m["id"] for m in models]
        self.assertEqual(len(ids), len(set(ids)))
        with open(os.path.join(tt.HERE, "results", "results.json"), encoding="utf-8") as f:
            res = json.load(f)
        self.assertTrue(set(res["tokens"]) <= set(ids))
        self.assertEqual(sorted(res["texts"]["flores"]), sorted(c for c, _ in tt.LANGUAGES))
        self.assertEqual(sorted(res["texts"]["udhr"]), sorted(tt.UDHR_FILES))
        with open(os.path.join(tt.HERE, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for name, text in tt.blocks(res, models).items():
            self.assertIn(text, readme, name)


if __name__ == "__main__":
    unittest.main()
