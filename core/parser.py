import re
from bs4 import BeautifulSoup
import markdownify
from langchain_community.document_loaders import PyPDFLoader

def clean_html(raw_html: str) -> str:
    """Uses BeautifulSoup to remove noisy web elements like navs, scripts, and styles."""
    soup = BeautifulSoup(raw_html, "html.parser")
    for element in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        element.decompose()
    return str(soup.body)

def html_to_markdown(raw_html: str) -> str:
    """Converts the cleaned HTML body into structured Markdown."""
    cleaned_html = clean_html(raw_html)
    md_text = markdownify.markdownify(cleaned_html, heading_style="ATX", strip=['img'])
    md_text = re.sub(r'\n{3,}', '\n\n', md_text)
    return md_text

def parse_pdf_to_markdown(pdf_path: str) -> str:
    """Extracts text from a local PDF and simulates a Markdown string for the chunker."""
    loader = PyPDFLoader(pdf_path)
    pages = loader.load()
    
    # We'll just prefix each page with a header so the MarkdownHeaderTextSplitter has something to grip
    markdown_pages = []
    for i, page in enumerate(pages):
        page_text = f"## Page {i + 1}\n\n{page.page_content}"
        markdown_pages.append(page_text)
        
    return "\n\n".join(markdown_pages)
