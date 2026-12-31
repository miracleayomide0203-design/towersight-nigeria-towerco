"""Rebuild everything: python run.py"""
import subprocess
import sys

STEPS = ["src.generate_data", "src.clean", "src.analytics", "src.sql_analysis", "src.models", "src.board", "src.export_web_data",
         "src.capture", "src.build_maps", "src.build_pptx", "src.build_pdf", "src.build_pbip"]
for s in STEPS:
    print("==>", s); subprocess.run([sys.executable, "-m", s], check=True)
subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], check=True)
