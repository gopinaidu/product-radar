import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import unittest
from product_radar.engine import pct_growth, classify, score

class EngineTests(unittest.TestCase):
    def test_growth(self):
        self.assertEqual(pct_growth(150,100),50)
        self.assertIsNone(pct_growth(10,0))
    def test_stage(self):
        self.assertEqual(classify([10,15,25,40]),"accelerating")
        self.assertEqual(classify([40,35,25,15]),"declining")
    def test_blockers(self):
        p=dict(product_id="x",product_name="Example",category="Home",selling_price="10",supplier_cost="9",shipping="3",fees="1",return_allowance="1",estimated_cac="2",competition_score="90",fulfillment_score="90",shipping_days="20",restricted_flag="true")
        w=[dict(search_interest=str(n),social_mentions=str(n)) for n in (10,20,30,40)]
        r=score(p,w)
        self.assertEqual(r["status"],"blocked")
        self.assertEqual(len(r["blockers"]),4)

if __name__=="__main__": unittest.main()
