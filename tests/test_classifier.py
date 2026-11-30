import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from product_radar.classifier import classify, classify_pending, get_candidates, override
from product_radar.trends import connection, insert_signals, parse_rss

RSS=b'''<rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
<item><title>bearista glass cold cup</title><pubDate>Mon, 30 Nov 2026 09:00:00 -0500</pubDate><ht:approx_traffic>500+</ht:approx_traffic></item>
<item><title>besiktas vs galatasaray</title><pubDate>Mon, 30 Nov 2026 08:00:00 -0500</pubDate><ht:approx_traffic>2K+</ht:approx_traffic></item>
<item><title>memory</title><pubDate>Mon, 30 Nov 2026 07:00:00 -0500</pubDate><ht:approx_traffic>500+</ht:approx_traffic></item>
</channel></rss>'''

class ClassifierTests(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(classify("bearista glass cold cup")["label"],"possible_product")
        self.assertEqual(classify("besiktas vs galatasaray")["label"],"non_product")
        self.assertEqual(classify("memory")["label"],"uncertain")
        self.assertEqual(classify("buy travel cable organizer")["label"],"product")
    def test_license_caution(self):
        r=classify("star wars toy")
        self.assertEqual(r["label"],"possible_product")
        self.assertIn("star wars",r["evidence"]["licensed_terms"])
    def test_persistence_and_override(self):
        with tempfile.TemporaryDirectory() as path:
            with connection(Path(path)/"radar.db") as cx:
                insert_signals(cx,parse_rss(RSS),"google_trends_rss","fixture")
                self.assertEqual(classify_pending(cx),3)
                self.assertEqual(classify_pending(cx),0)
                initial=get_candidates(cx)
                self.assertEqual([r["term"] for r in initial],["bearista glass cold cup"])
                signal=cx.execute("SELECT signal_id FROM trend_signals WHERE term='memory'").fetchone()[0]
                override(cx,signal,"possible_product","Reviewer identified product context")
                updated=get_candidates(cx)
                self.assertEqual(len(updated),2)
                self.assertEqual([r for r in updated if r["term"]=="memory"][0]["review_note"],"Reviewer identified product context")
                self.assertEqual(classify_pending(cx,reclassify=True),3)
                self.assertEqual(len(get_candidates(cx)),2)
    def test_requires_reason_for_override(self):
        with tempfile.TemporaryDirectory() as path:
            with connection(Path(path)/"radar.db") as cx:
                insert_signals(cx,parse_rss(RSS),"google_trends_rss","fixture")
                signal=cx.execute("SELECT signal_id FROM trend_signals LIMIT 1").fetchone()[0]
                with self.assertRaises(ValueError):
                    override(cx,signal,"product","   ")

if __name__=="__main__":
    unittest.main()
