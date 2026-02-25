import os
import json
from pypdf import PdfReader

def analyze_missing():
    mapping_file = r"data\pdf_to_nom_mapping.json"
    pdf_dir = r"F:\NOM_NMX_PDFs"
    
    with open(mapping_file, "r", encoding="utf-8") as f:
        mapping = json.load(f)
        
    missing_files = [k for k, v in mapping.items() if v is None]
    
    print(f"Analyzing {len(missing_files)} missing files...")
    
    empty_text_count = 0
    has_text_count = 0
    
    for filename in missing_files[:20]: # Test first 20
        filepath = os.path.join(pdf_dir, filename)
        if not os.path.exists(filepath):
            continue
            
        try:
            reader = PdfReader(filepath)
            # Check first two pages
            text = ""
            for i in range(min(2, len(reader.pages))):
                extracted = reader.pages[i].extract_text()
                if extracted:
                    text += extracted
                    
            text = text.strip()
            if not text:
                print(f"[{filename}]: NO TEXT (Likely scanned image)")
                empty_text_count += 1
            else:
                # Print first 200 chars normalized
                preview = " ".join(text[:200].split())
                print(f"[{filename}]: HAS TEXT -> {preview}")
                has_text_count += 1
                
        except Exception as e:
            print(f"[{filename}]: ERROR reading PDF -> {e}")
            
    print(f"\nSample of 20 - No Text (Scanned): {empty_text_count}, Has Text: {has_text_count}")

if __name__ == "__main__":
    analyze_missing()
