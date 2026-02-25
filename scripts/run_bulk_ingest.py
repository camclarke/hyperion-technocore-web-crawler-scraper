import asyncio
import sys
import os

# Ensure the core module is discoverable
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.browser import scrape_dynamic_page
from core.parser import html_to_markdown
from core.gemini_pipeline import GeminiPipeline

async def run_fcc_scrape_test():
    target_url = "https://www.ecfr.gov/current/title-47"
    print(f"--- Starting Phase 1 Gemini Bulk Scraper Test ---")
    
    # 1. Scrape the DOM
    html_content = await scrape_dynamic_page(target_url)
    
    # 2. Parse down to Markdown
    markdown_content = html_to_markdown(html_content)
    
    # 3. Initialize Gemini and Process
    pipeline = GeminiPipeline()
    documents = pipeline.chunk_document(markdown_content)
    pipeline.ingest_to_local_db(documents, target_url)
    
    print("\n✅ Successfully completed test crawl with Google Gemini!")

if __name__ == "__main__":
    asyncio.run(run_fcc_scrape_test())
