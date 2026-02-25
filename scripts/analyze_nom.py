import asyncio
from playwright.async_api import async_playwright

async def analyze_nom_portal():
    url = "https://platiica.economia.gob.mx/normalizacion/catalogo-mexicano-de-normaswd_asp-id29/"
    print(f"Navigating to {url}...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        
        try:
            await page.goto(url, wait_until="networkidle", timeout=60000)
            print("Page loaded successfully.")
            
            html = await page.content()
            with open("nom_dump.html", "w", encoding="utf-8") as f:
                f.write(html)
            print("Dumped HTML to nom_dump.html")
                
        except Exception as e:
            print(f"Error accessing the site: {e}")
            
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(analyze_nom_portal())
