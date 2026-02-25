import asyncio
import os
import sys
import re
import random
import aiohttp
from playwright.async_api import async_playwright
from urllib.parse import urljoin
from bs4 import BeautifulSoup

# Ensure we can import from core even when running from scripts directory
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.parser import parse_pdf_to_markdown
from core.gemini_pipeline import GeminiPipeline

class NomCrawler:
    def __init__(self, download_dir=r"F:\NOM_NMX_PDFs"):
        self.base_url = "https://platiica.economia.gob.mx/normalizacion/catalogo-mexicano-de-normaswd_asp-id29/"
        self.download_dir = download_dir
        os.makedirs(self.download_dir, exist_ok=True)
        # We want to capture both Mandatory (NOM) and Voluntary (NMX) Norms
        self.doc_pattern = re.compile(r'/(nom|nmx)-', re.IGNORECASE)

    async def run_download_stage(self):
        print(f"--- Starting NOM/NMX Crawler (Download Stage) ---")
        detail_links = await self.harvest_detail_links()
        
        # Filter out noise, ensure we only hit actual NOM or NMX definition pages
        valid_links = [link for link in detail_links if self.doc_pattern.search(link)]
        print(f"Filtered down to {len(valid_links)} actual NOM/NMX pages.")
        
        # Run the full list for production
        print(f"Extracting PDF URLs from {len(valid_links)} links (This may take a while)...")
        pdf_urls = await self.extract_pdf_urls_concurrently(valid_links)
        print(f"Found {len(pdf_urls)} PDF links.")
        
        downloaded_files = await self.download_pdfs_concurrently(pdf_urls)
        print(f"✅ Download Stage complete! Saved/Verified {len([f for f in downloaded_files if f])} files.")

    def run_embedding_stage(self):
        print(f"--- Starting Embedding Stage ---")
        # Process all the PDFs in the download dir into Gemini / ChromaDB
        downloaded_files = [os.path.join(self.download_dir, f) for f in os.listdir(self.download_dir) if f.endswith('.pdf')]
        print(f"[Embedding] Initializing Gemini Pipeline for {len(downloaded_files)} local PDFs...")
        pipeline = GeminiPipeline()
        
        for file_path in downloaded_files:
            print(f"  -> Vectorizing: {file_path}")
            try:
                markdown_content = parse_pdf_to_markdown(file_path)
                documents = pipeline.chunk_document(markdown_content)
                pipeline.ingest_to_local_db(documents, file_path)
            except Exception as e:
                print(f"  ❌ Failed to process {file_path}: {e}")
            
        print("✅ NOM Crawler Embedding Stage finished successfully!")

    async def harvest_detail_links(self) -> list[str]:
        print(f"[Browser] Booting Playwright to scrape {self.base_url}...")
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36"
            )
            page = await context.new_page()
            
            await page.goto(self.base_url, wait_until="domcontentloaded")
            
            print("[Search] Firing 'NOM' query into Ajax Search Pro...")
            # Using the selector discovered by the subagent
            await page.fill("input.orig", "NOM")
            await page.keyboard.press("Enter")
            
            # Wait for initial results container to appear
            await page.wait_for_selector(".asp_res_loader", state="hidden", timeout=15000)
            await page.wait_for_selector("a.asp_res_url", timeout=15000)
            
            print("[Pagination] Bypassing infinite scroll... (This can take a few minutes for 5000+ items)")
            
            # Infinite scroll logic: keep scrolling to the bottom until the result count stops growing
            previous_count = 0
            same_count_iterations = 0
            max_patience = 10  # Increased patience from 5 to 10
            
            # For production, we want to capture all 5000+ items
            dev_cap = 500  # High enough to get everything, as it pulls ~100 items per scroll
            scroll_attempts = 0
            
            while same_count_iterations < max_patience and scroll_attempts < dev_cap:
                scroll_attempts += 1
                
                # Scroll completely to the bottom to trigger the XHR
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                
                # Wait a moment for XHR to fire and DOM to update
                await asyncio.sleep(3) # Increase waiting time for slow servers
                
                # Check how many links we have now
                current_elements = await page.locator("a.asp_res_url").count()
                
                print(f"   Scroll {scroll_attempts}: Loaded {current_elements} results...")
                
                if current_elements == previous_count:
                    same_count_iterations += 1
                else:
                    same_count_iterations = 0  # Reset patience if we got new items
                    previous_count = current_elements
            
            # Now extract the actual hrefs from the DOM
            print("[Extraction] Harvesting raw hrefs from the DOM...")
            links = await page.eval_on_selector_all(
                "a.asp_res_url", 
                "elements => elements.map(e => e.href)"
            )
            
            await browser.close()
            return list(set(links)) # Deduplicate

    async def extract_pdf_urls_concurrently(self, urls: list[str]) -> list[str]:
        # We don't need Playwright overhead just to GET static HTML detail pages, aiohttp is dramatically faster
        pdf_links: list[str] = []
        timeout = aiohttp.ClientTimeout(total=45)
        
        # Restrict concurrent requests to 15 at a time to avoid Server 503 drops
        semaphore = asyncio.Semaphore(15)
        
        async def fetch_with_sem(session: aiohttp.ClientSession, url: str) -> str | None:
            async with semaphore:
                await asyncio.sleep(random.uniform(2, 10))
                return await self._fetch_pdf_url_from_page(session, url)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            tasks = [fetch_with_sem(session, url) for url in urls]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, str) and result.lower().endswith(".pdf"):
                    pdf_links.append(result)
                elif isinstance(result, Exception):
                    print(f"Error fetching detail page: {result}")
                    
        return pdf_links

    async def _fetch_pdf_url_from_page(self, session: aiohttp.ClientSession, url: str) -> str | None:
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    html = await response.text()
                    soup = BeautifulSoup(html, "html.parser")
                    
                    # Look for any link that ends in .pdf
                    for a_tag in soup.find_all("a", href=True):
                        href = a_tag["href"]
                        if href.lower().endswith(".pdf"):
                            # Ensure absolute URL
                            return urljoin(url, href)
        except Exception as e:
            print(f"Failed to extract from {url}: {e}")
            with open("failed_urls.log", "a") as err_f:
                err_f.write(f"FETCH_ERROR: {url} - {str(e)}\n")
            
        return None

    async def download_pdfs_concurrently(self, pdf_urls: list[str]) -> list[str]:
        print(f"[Download] Fetching {len(pdf_urls)} PDFs concurrently to {self.download_dir}...")
        # Government servers often have expired or self-signed certs
        connector = aiohttp.TCPConnector(ssl=False)
        semaphore = asyncio.Semaphore(15)
        
        async def download_with_sem(session: aiohttp.ClientSession, url: str) -> str | None:
            async with semaphore:
                await asyncio.sleep(random.uniform(2, 10))
                return await self._download_single_pdf(session, url)
                
        async with aiohttp.ClientSession(connector=connector) as session:
            tasks = [download_with_sem(session, url) for url in pdf_urls]
            results = await asyncio.gather(*tasks)
            return [r for r in results if isinstance(r, str)]

    async def _download_single_pdf(self, session: aiohttp.ClientSession, url: str):
        filename = url.split("/")[-1]
        filepath = os.path.join(self.download_dir, filename)
        
        # Don't re-download if we already have it
        if os.path.exists(filepath):
            print(f"  ⏭️ Skipped (Already exists): {filename}")
            return filepath
            
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    with open(filepath, 'wb') as f:
                        f.write(await response.read())
                    print(f"  ✅ Saved: {filename}")
                    return filepath
                else:
                    print(f"  ❌ Failed (HTTP {response.status}): {url}")
                    with open("failed_urls.log", "a") as err_f:
                        err_f.write(f"DOWNLOAD_ERROR: {url} - HTTP {response.status}\n")
        except Exception as e:
             print(f"  ❌ Error downloading {filename}: {e}")
             with open("failed_urls.log", "a") as err_f:
                 err_f.write(f"DOWNLOAD_ERROR: {url} - {str(e)}\n")
             
        return None

if __name__ == "__main__":
    crawler = NomCrawler(download_dir=r"F:\NOM_NMX_PDFs")
    
    # Stage 1: Scrape & Download 
    # (You can comment this out once you have the PDFs to save time)
    asyncio.run(crawler.run_download_stage())
    
    # Stage 2: Embed all downloaded PDFs
    # COMMENTED OUT FOR OVERNIGHT RUN: crawler.run_embedding_stage()
    
    print("--- Download sequence complete! ---")
