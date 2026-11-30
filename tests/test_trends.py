import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from product_radar.trends import parse_rss,parse_explore_csv,connection,insert_signals,parse_volume

RSS=b'''<rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
<item><title>drawer organizer</title><pubDate>Mon, 30 Nov 2026 09:00:00 -0500</pubDate><ht:approx_traffic>2K+</ht:approx_traffic></item>
</channel></rss>'''
CSV=b'Category: All categories\n\nWeek,drawer organizer: (United States)\n2026-11-01,18\n2026-11-08,31\n2026-11-15,<1\n2026-11-22,44\n'

class TestTrends(unittest.TestCase):
 def test_rss_parse(self):
  r=parse_rss(RSS)
  self.assertEqual(len(r),1)
  self.assertEqual(r[0]["value"],2000)
  self.assertEqual(r[0]["observed_at"],"2026-11-30T14:00:00+00:00")
 def test_csv_parse(self):
  r=parse_explore_csv(CSV,"drawer organizer","US","fixture")
  self.assertEqual(len(r),4)
  self.assertEqual(r[2]["value"],0.5)
 def test_deduplication(self):
  with tempfile.TemporaryDirectory() as directory:
   with connection(Path(directory)/"db.sqlite") as db:
    r=parse_rss(RSS)
    self.assertEqual(insert_signals(db,r,"google_trends_rss","fixture"),1)
    self.assertEqual(insert_signals(db,r,"google_trends_rss","fixture"),0)
 def test_invalid_csv(self):
  with self.assertRaises(ValueError):
   parse_explore_csv("Week,a,b\n2026-11-01,10,20","a","US","fixture")
 def test_volume(self):
  self.assertEqual(parse_volume("10K+"),10000)
  self.assertIsNone(parse_volume("unknown"))

if __name__=="__main__":unittest.main()
