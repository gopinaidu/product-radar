"""Run synthetic demo opportunity rankings (not live data)."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from product_radar.engine import run

if __name__=="__main__":
    run()
