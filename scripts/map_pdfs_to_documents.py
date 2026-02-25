import os
import re
import json
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from pypdf import PdfReader
except ImportError:
    import sys
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pypdf"])
    from pypdf import PdfReader

def extract_document_name(text):
    # Strict matching first
    pattern = re.compile(r'\b(?:PROY-)?(?:NOM|NMX)[-A-Za-z0-9/]+-\d{2,4}\b', re.IGNORECASE)
    match = pattern.search(text)
    if match:
        return match.group(0).upper(), "EXACT_MATCH"
    
    # Fallback to general text sample (Title/Objective)
    text = " ".join(text.split()) # Normalize whitespace
    if text:
        return "[UNMAPPED TEXT]: " + text[:300] + "...", "SNIPPET"
        
    return "[SCANNED/NO TEXT]", "NO_TEXT"

def process_single_pdf(filepath):
    filename = os.path.basename(filepath)
    try:
        reader = PdfReader(filepath)
        if len(reader.pages) > 0:
            text = ""
            for i in range(min(2, len(reader.pages))):
                extracted = reader.pages[i].extract_text()
                if extracted:
                    text += extracted + "\n"
                
            doc_name, match_type = extract_document_name(text)
            return filename, doc_name, match_type
    except Exception as e:
        return filename, f"[ERROR PROCESSING PDF: {str(e)}]", "ERROR"
    return filename, "[EMPTY PDF]", "ERROR"

def main():
    parser = argparse.ArgumentParser(description="Map downloaded PDFs to Document names or text snippets.")
    parser.add_argument("--pdf-dir", default=r"F:\NOM_NMX_PDFs", help="Directory containing PDFs")
    parser.add_argument("--output", default=r"data\pdf_file_name_to_document_name_mapping_complete.json", help="Output JSON mapping file")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of files to process (0 for all)")
    parser.add_argument("--workers", type=int, default=8, help="Number of concurrent workers")
    args = parser.parse_args()

    pdf_dir = args.pdf_dir
    if not os.path.exists(pdf_dir):
        print(f"Error: Directory {pdf_dir} does not exist.")
        return

    files = [f for f in os.listdir(pdf_dir) if f.lower().endswith('.pdf')]
    if args.limit > 0:
        files = files[:args.limit]

    print(f"Found {len(files)} PDFs. Processing with {args.workers} workers...")
    
    mapping = {}
    stats = {
        "EXACT_MATCH": 0,
        "SNIPPET": 0,
        "NO_TEXT": 0,
        "ERROR": 0
    }

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        filepaths = [os.path.join(pdf_dir, f) for f in files]
        futures = {executor.submit(process_single_pdf, fp): fp for fp in filepaths}
        
        for i, future in enumerate(as_completed(futures), 1):
            filename, doc_name, match_type = future.result()
            mapping[filename] = doc_name
            stats[match_type] += 1
                
            if i % 100 == 0 or i == len(files):
                print(f"Progress: {i}/{len(files)} | Exact: {stats['EXACT_MATCH']} | Snippet: {stats['SNIPPET']} | No Text: {stats['NO_TEXT']}")

    # Ensure output directory exists
    output_path = os.path.abspath(args.output)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=2, ensure_ascii=False)
        
    print(f"\n[DONE] Mapping complete! Saved to {output_path}")
    print(f"Total processed: {len(files)}")
    print(f"Exact Standard Matches (NOM/NMX): {stats['EXACT_MATCH']}")
    print(f"Text Snippets Extracted: {stats['SNIPPET']}")
    print(f"Scanned Images (No Text): {stats['NO_TEXT']}")
    print(f"Errors processing: {stats['ERROR']}")

if __name__ == "__main__":
    main()
