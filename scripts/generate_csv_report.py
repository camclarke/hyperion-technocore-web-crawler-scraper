import json
import csv
import os

def generate_csv_report():
    input_file = r"data\pdf_file_name_to_document_name_mapping_complete.json"
    output_file = r"data\document_mapping_report.csv"
    
    if not os.path.exists(input_file):
        print(f"Error: Could not find mapping file '{input_file}'")
        return
        
    print(f"Reading mapping data from {input_file}...")
    with open(input_file, "r", encoding="utf-8") as f:
        mapping = json.load(f)
        
    # Prepare sorting categories for analytical clarity
    exact_matches = []
    snippets = []
    no_text = []
    errors = []
    
    for filename, doc_name in mapping.items():
        if doc_name == "[SCANNED/NO TEXT]":
            no_text.append([filename, doc_name, "Needs Manual Review (Scanned Image)"])
        elif doc_name.startswith("[UNMAPPED TEXT]:"):
            snippets.append([filename, doc_name, "Fallback Snippet Extracted"])
        elif doc_name.startswith("[ERROR"):
            errors.append([filename, doc_name, "Failed to Parse"])
        else:
            exact_matches.append([filename, doc_name, "Exact Match"])
            
    # Sort each category alphabetically by filename for readability
    exact_matches.sort(key=lambda x: x[0])
    snippets.sort(key=lambda x: x[0])
    no_text.sort(key=lambda x: x[0])
    errors.sort(key=lambda x: x[0])
    
    # Combine lists in order of most useful first
    all_rows = exact_matches + snippets + no_text + errors
    
    print(f"Writing {len(all_rows)} rows to {output_file}...")
    
    with open(output_file, "w", newline="", encoding="utf-8-sig") as csvfile:
        writer = csv.writer(csvfile)
        # Write generic header
        writer.writerow(["Original PDF Filename", "Extracted Document Identifier / Title", "Match Status"])
        writer.writerows(all_rows)
        
    print(f"✅ Successfully generated human-readable report!")
    print(f"You can now open '{output_file}' in Excel or any spreadsheet software.")

if __name__ == "__main__":
    generate_csv_report()
