import asyncio
from playwright.async_api import async_playwright

async def scrape_dynamic_page(url: str) -> str:
    """
    Spawns a headless Chromium browser using Playwright to load dynamic SPAs
    and wait for JavaScript tables to render before capturing the HTML.
    """
    print(f"[Browser] Navigating to: {url}")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        
        # Wait for the DOM to load (networkidle can hang on government tracking pixels)
        await page.goto(url, wait_until="domcontentloaded")
        
        # Extract fully rendered HTML
        content = await page.content()
        await browser.close()
        return content
