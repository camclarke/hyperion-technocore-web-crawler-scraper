import os
import sys
import re
import json

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.parser import parse_pdf_to_markdown

def extract_nom_name(text):
    # Match patterns like NOM-114-SSA1-1994, NMX-AA-038-SCFI-2001, etc.
    # PROY-NOM... might also be present but let's stick to NOM/NMX for now.
    # A standard NOM has: NOM (or NMX) - [Numbers] - [Letters] - [Year]
    # Another example: NOM-002-SAG/GAN-2016
    pattern = re.compile(r'\b(?:PROY-)?(?:NOM|NMX|EM|CCNN)[-A-Za-z0-9/]+-\d{2,4}\b')
    match = pattern.search(text)
    if match:
        return match.group(0)
    return None

def test_extraction():
    pdf_dir = r"F:\NOM_NMX_PDFs"
    files = os.listdir(pdf_dir)[:5]  # Test with first 5 files
    
    mapping = {}
    for filename in files:
        if not filename.lower().endswith(".pdf"):
            continue
        
        filepath = os.path.join(pdf_dir, filename)
        print(f"Processing {filename}...")
        try:
            # Only read the first page or so to be fast, but parse_pdf_to_markdown reads all.
            # We'll just use it as is for the test.
            md_text = parse_pdf_to_markdown(filepath)
            # Limit the search to the first few thousands characters
            nom_name = extract_nom_name(md_text[:5000])
            print(f"  -> Extracted: {nom_name}")
            mapping[filename] = nom_name
        except Exception as e:
            print(f"  -> Error: {e}")
            mapping[filename] = None
            
    print("\nMapping Result:")
    print(json.dumps(mapping, indent=2))

if __name__ == "__main__":
    test_extraction()
