"""CLI entry point for relevance classification."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from product_radar.classifier import main

if __name__=="__main__":
    main()
