"""
Web Scraper - Handles web scraping with multiple methods and fallbacks
"""

import asyncio
import aiohttp
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse
import hashlib
import os
import json
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup
import newspaper
from newspaper import Article

# Optional imports for advanced scraping
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options as ChromeOptions
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

try:
    from playwright.async_api import async_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

from ..utils.config import Config
from ..utils.logger import setup_logger


@dataclass
class ScrapedContent:
    """Structure for scraped content"""
    url: str
    title: str
    content: str
    publish_date: Optional[datetime]
    author: Optional[str]
    meta_description: str
    images: List[str]
    links: List[str]
    word_count: int
    scraping_method: str
    scraping_time: datetime
    success: bool
    error: Optional[str] = None


class WebScraper:
    """Comprehensive web scraper with multiple fallback methods"""
    
    def __init__(self, config: Config):
        self.config = config
        self.logger = setup_logger(__name__)
        
        # Scraping settings
        self.timeout = config.get('research.timeout', 15)
        self.user_agent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        self.max_retries = config.get('performance.retry_attempts', 3)
        self.retry_delay = config.get('performance.retry_delay', 2)
        
        # Cache settings
        self.cache_enabled = config.get('output.save_research_data', True)
        self.cache_dir = config.get('output.cache_directory', 'cache')
        self.cache_ttl = config.get('performance.cache_ttl', 3600)
        
        # Create cache directory
        if self.cache_enabled:
            os.makedirs(self.cache_dir, exist_ok=True)
        
        # Initialize session
        self.session = None
        
        self.logger.info("Web Scraper initialized")
    
    async def scrape_url(self, url: str, method: str = 'auto') -> Optional[ScrapedContent]:
        """
        Scrape content from a URL using the best available method
        
        Args:
            url: URL to scrape
            method: Scraping method ('auto', 'requests', 'newspaper', 'selenium', 'playwright')
            
        Returns:
            ScrapedContent object or None if failed
        """
        self.logger.debug(f"Scraping URL: {url} with method: {method}")
        
        # Check cache first
        if self.cache_enabled:
            cached_content = await self._get_cached_content(url)
            if cached_content:
                self.logger.debug(f"Cache hit for URL: {url}")
                return cached_content
        
        # Try scraping with specified or auto method
        scraped_content = None
        
        if method == 'auto':
            scraped_content = await self._scrape_with_fallback(url)
        elif method == 'requests':
            scraped_content = await self._scrape_with_requests(url)
        elif method == 'newspaper':
            scraped_content = await self._scrape_with_newspaper(url)
        elif method == 'selenium' and SELENIUM_AVAILABLE:
            scraped_content = await self._scrape_with_selenium(url)
        elif method == 'playwright' and PLAYWRIGHT_AVAILABLE:
            scraped_content = await self._scrape_with_playwright(url)
        else:
            self.logger.error(f"Unknown or unavailable scraping method: {method}")
            return None
        
        # Cache successful results
        if scraped_content and scraped_content.success and self.cache_enabled:
            await self._cache_content(scraped_content)
        
        return scraped_content
    
    async def _scrape_with_fallback(self, url: str) -> Optional[ScrapedContent]:
        """Try multiple scraping methods with fallback"""
        methods = ['newspaper', 'requests']
        
        # Add advanced methods if available
        if SELENIUM_AVAILABLE and self.config.get('ENABLE_SELENIUM', False):
            methods.append('selenium')
        if PLAYWRIGHT_AVAILABLE:
            methods.append('playwright')
        
        for method in methods:
            try:
                if method == 'newspaper':
                    result = await self._scrape_with_newspaper(url)
                elif method == 'requests':
                    result = await self._scrape_with_requests(url)
                elif method == 'selenium':
                    result = await self._scrape_with_selenium(url)
                elif method == 'playwright':
                    result = await self._scrape_with_playwright(url)
                
                if result and result.success and len(result.content.strip()) > 100:
                    self.logger.debug(f"Successfully scraped {url} with method: {method}")
                    return result
                    
            except Exception as e:
                self.logger.debug(f"Method {method} failed for {url}: {str(e)}")
                continue
        
        # All methods failed
        self.logger.warning(f"All scraping methods failed for URL: {url}")
        return ScrapedContent(
            url=url,
            title="",
            content="",
            publish_date=None,
            author=None,
            meta_description="",
            images=[],
            links=[],
            word_count=0,
            scraping_method="failed",
            scraping_time=datetime.now(),
            success=False,
            error="All scraping methods failed"
        )
    
    async def _scrape_with_requests(self, url: str) -> Optional[ScrapedContent]:
        """Scrape using requests and BeautifulSoup"""
        try:
            if not self.session:
                self.session = aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                    headers={'User-Agent': self.user_agent}
                )
            
            async with self.session.get(url) as response:
                if response.status != 200:
                    raise Exception(f"HTTP {response.status}")
                
                html = await response.text()
                soup = BeautifulSoup(html, 'html.parser')
                
                # Extract content
                title = self._extract_title(soup)
                content = self._extract_main_content(soup)
                meta_description = self._extract_meta_description(soup)
                author = self._extract_author(soup)
                publish_date = self._extract_publish_date(soup)
                images = self._extract_images(soup, url)
                links = self._extract_links(soup, url)
                
                return ScrapedContent(
                    url=url,
                    title=title,
                    content=content,
                    publish_date=publish_date,
                    author=author,
                    meta_description=meta_description,
                    images=images,
                    links=links,
                    word_count=len(content.split()),
                    scraping_method="requests",
                    scraping_time=datetime.now(),
                    success=True
                )
                
        except Exception as e:
            self.logger.error(f"Requests scraping failed for {url}: {str(e)}")
            return None
    
    async def _scrape_with_newspaper(self, url: str) -> Optional[ScrapedContent]:
        """Scrape using newspaper3k library"""
        try:
            # Run in thread pool since newspaper3k is synchronous
            loop = asyncio.get_event_loop()
            
            def scrape_with_newspaper_sync():
                article = Article(url)
                article.download()
                article.parse()
                
                # Try to extract publish date
                try:
                    article.nlp()
                except:
                    pass  # NLP processing is optional
                
                return article
            
            article = await loop.run_in_executor(None, scrape_with_newspaper_sync)
            
            if not article.text:
                raise Exception("No content extracted")
            
            return ScrapedContent(
                url=url,
                title=article.title or "",
                content=article.text,
                publish_date=article.publish_date,
                author=", ".join(article.authors) if article.authors else None,
                meta_description=article.meta_description or "",
                images=list(article.images),
                links=[],  # newspaper3k doesn't extract links
                word_count=len(article.text.split()),
                scraping_method="newspaper",
                scraping_time=datetime.now(),
                success=True
            )
            
        except Exception as e:
            self.logger.error(f"Newspaper scraping failed for {url}: {str(e)}")
            return None
    
    async def _scrape_with_selenium(self, url: str) -> Optional[ScrapedContent]:
        """Scrape using Selenium (for JavaScript-heavy sites)"""
        if not SELENIUM_AVAILABLE:
            return None
            
        try:
            # Run in thread pool since Selenium is synchronous
            loop = asyncio.get_event_loop()
            
            def scrape_with_selenium_sync():
                options = ChromeOptions()
                options.add_argument('--headless')
                options.add_argument('--no-sandbox')
                options.add_argument('--disable-dev-shm-usage')
                options.add_argument(f'--user-agent={self.user_agent}')
                
                driver = webdriver.Chrome(options=options)
                
                try:
                    driver.set_page_load_timeout(self.timeout)
                    driver.get(url)
                    
                    # Wait for content to load
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.TAG_NAME, "body"))
                    )
                    
                    # Extract content using BeautifulSoup
                    soup = BeautifulSoup(driver.page_source, 'html.parser')
                    
                    title = self._extract_title(soup)
                    content = self._extract_main_content(soup)
                    meta_description = self._extract_meta_description(soup)
                    author = self._extract_author(soup)
                    publish_date = self._extract_publish_date(soup)
                    images = self._extract_images(soup, url)
                    links = self._extract_links(soup, url)
                    
                    return {
                        'title': title,
                        'content': content,
                        'meta_description': meta_description,
                        'author': author,
                        'publish_date': publish_date,
                        'images': images,
                        'links': links
                    }
                    
                finally:
                    driver.quit()
            
            result = await loop.run_in_executor(None, scrape_with_selenium_sync)
            
            return ScrapedContent(
                url=url,
                title=result['title'],
                content=result['content'],
                publish_date=result['publish_date'],
                author=result['author'],
                meta_description=result['meta_description'],
                images=result['images'],
                links=result['links'],
                word_count=len(result['content'].split()),
                scraping_method="selenium",
                scraping_time=datetime.now(),
                success=True
            )
            
        except Exception as e:
            self.logger.error(f"Selenium scraping failed for {url}: {str(e)}")
            return None
    
    async def _scrape_with_playwright(self, url: str) -> Optional[ScrapedContent]:
        """Scrape using Playwright (modern alternative to Selenium)"""
        if not PLAYWRIGHT_AVAILABLE:
            return None
            
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent=self.user_agent
                )
                page = await context.new_page()
                
                # Set timeout
                page.set_default_timeout(self.timeout * 1000)
                
                await page.goto(url)
                
                # Wait for content to load
                await page.wait_for_load_state('networkidle')
                
                # Get page content
                html = await page.content()
                soup = BeautifulSoup(html, 'html.parser')
                
                title = self._extract_title(soup)
                content = self._extract_main_content(soup)
                meta_description = self._extract_meta_description(soup)
                author = self._extract_author(soup)
                publish_date = self._extract_publish_date(soup)
                images = self._extract_images(soup, url)
                links = self._extract_links(soup, url)
                
                await browser.close()
                
                return ScrapedContent(
                    url=url,
                    title=title,
                    content=content,
                    publish_date=publish_date,
                    author=author,
                    meta_description=meta_description,
                    images=images,
                    links=links,
                    word_count=len(content.split()),
                    scraping_method="playwright",
                    scraping_time=datetime.now(),
                    success=True
                )
                
        except Exception as e:
            self.logger.error(f"Playwright scraping failed for {url}: {str(e)}")
            return None
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract title from HTML"""
        # Try multiple selectors
        selectors = [
            'h1',
            'title',
            '[property="og:title"]',
            '.entry-title',
            '.post-title',
            '.article-title'
        ]
        
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                text = element.get_text().strip()
                if text and len(text) > 5:
                    return text
        
        return "No title found"
    
    def _extract_main_content(self, soup: BeautifulSoup) -> str:
        """Extract main content from HTML"""
        # Remove unwanted elements
        for element in soup(['script', 'style', 'nav', 'header', 'footer', 'aside', 'advertisement']):
            element.decompose()
        
        # Try multiple content selectors
        content_selectors = [
            'article',
            '.entry-content',
            '.post-content',
            '.article-content',
            '.content',
            'main',
            '.main-content',
            '#content',
            '.post-body'
        ]
        
        for selector in content_selectors:
            element = soup.select_one(selector)
            if element:
                text = element.get_text(separator='\n', strip=True)
                if len(text) > 200:  # Minimum content length
                    return self._clean_text(text)
        
        # Fallback: extract all paragraph text
        paragraphs = soup.find_all('p')
        if paragraphs:
            text = '\n'.join([p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True)])
            if len(text) > 200:
                return self._clean_text(text)
        
        # Last resort: body text
        body = soup.find('body')
        if body:
            text = body.get_text(separator='\n', strip=True)
            return self._clean_text(text)
        
        return ""
    
    def _extract_meta_description(self, soup: BeautifulSoup) -> str:
        """Extract meta description"""
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc:
            return meta_desc.get('content', '')
        
        og_desc = soup.find('meta', attrs={'property': 'og:description'})
        if og_desc:
            return og_desc.get('content', '')
        
        return ""
    
    def _extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract author information"""
        # Try multiple author selectors
        author_selectors = [
            '[rel="author"]',
            '.author',
            '.byline',
            '[property="article:author"]',
            '.post-author',
            '.entry-author'
        ]
        
        for selector in author_selectors:
            element = soup.select_one(selector)
            if element:
                text = element.get_text().strip()
                if text:
                    return text
        
        return None
    
    def _extract_publish_date(self, soup: BeautifulSoup) -> Optional[datetime]:
        """Extract publish date"""
        # Try multiple date selectors
        date_selectors = [
            '[property="article:published_time"]',
            '[property="article:modified_time"]',
            'time[datetime]',
            '.published',
            '.post-date',
            '.entry-date'
        ]
        
        for selector in date_selectors:
            element = soup.select_one(selector)
            if element:
                date_str = element.get('datetime') or element.get('content') or element.get_text()
                if date_str:
                    try:
                        # Try parsing various date formats
                        from dateutil import parser
                        return parser.parse(date_str)
                    except:
                        continue
        
        return None
    
    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract image URLs"""
        images = []
        
        # Find all images
        img_elements = soup.find_all('img', src=True)
        
        for img in img_elements:
            src = img['src']
            # Convert relative URLs to absolute
            full_url = urljoin(base_url, src)
            if full_url not in images:
                images.append(full_url)
        
        return images[:10]  # Limit to 10 images
    
    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract internal and external links"""
        links = []
        
        # Find all links
        link_elements = soup.find_all('a', href=True)
        
        for link in link_elements:
            href = link['href']
            # Convert relative URLs to absolute
            full_url = urljoin(base_url, href)
            if full_url not in links and full_url != base_url:
                links.append(full_url)
        
        return links[:20]  # Limit to 20 links
    
    def _clean_text(self, text: str) -> str:
        """Clean extracted text"""
        # Remove extra whitespace and normalize
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        cleaned_text = '\n'.join(lines)
        
        # Remove very short lines (likely navigation/UI elements)
        lines = [line for line in lines if len(line) > 10]
        
        return '\n'.join(lines)
    
    async def _get_cached_content(self, url: str) -> Optional[ScrapedContent]:
        """Get content from cache if available and not expired"""
        try:
            cache_key = hashlib.md5(url.encode()).hexdigest()
            cache_file = os.path.join(self.cache_dir, f"{cache_key}.json")
            
            if not os.path.exists(cache_file):
                return None
            
            # Check if cache is expired
            cache_time = datetime.fromtimestamp(os.path.getmtime(cache_file))
            if datetime.now() - cache_time > timedelta(seconds=self.cache_ttl):
                os.remove(cache_file)
                return None
            
            # Load cached content
            with open(cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Convert back to ScrapedContent
            data['scraping_time'] = datetime.fromisoformat(data['scraping_time'])
            if data['publish_date']:
                data['publish_date'] = datetime.fromisoformat(data['publish_date'])
            
            return ScrapedContent(**data)
            
        except Exception as e:
            self.logger.debug(f"Cache read failed for {url}: {str(e)}")
            return None
    
    async def _cache_content(self, content: ScrapedContent):
        """Cache scraped content"""
        try:
            cache_key = hashlib.md5(content.url.encode()).hexdigest()
            cache_file = os.path.join(self.cache_dir, f"{cache_key}.json")
            
            # Convert to JSON-serializable format
            data = {
                'url': content.url,
                'title': content.title,
                'content': content.content,
                'publish_date': content.publish_date.isoformat() if content.publish_date else None,
                'author': content.author,
                'meta_description': content.meta_description,
                'images': content.images,
                'links': content.links,
                'word_count': content.word_count,
                'scraping_method': content.scraping_method,
                'scraping_time': content.scraping_time.isoformat(),
                'success': content.success,
                'error': content.error
            }
            
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
        except Exception as e:
            self.logger.debug(f"Cache write failed for {content.url}: {str(e)}")
    
    async def bulk_scrape(self, urls: List[str], max_concurrent: int = None) -> List[ScrapedContent]:
        """Scrape multiple URLs concurrently"""
        max_concurrent = max_concurrent or self.config.get('performance.concurrent_requests', 3)
        
        self.logger.info(f"Bulk scraping {len(urls)} URLs with max {max_concurrent} concurrent requests")
        
        results = []
        
        # Process URLs in batches
        for i in range(0, len(urls), max_concurrent):
            batch = urls[i:i + max_concurrent]
            
            tasks = [self.scrape_url(url) for url in batch]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in batch_results:
                if isinstance(result, Exception):
                    self.logger.error(f"Bulk scraping error: {str(result)}")
                elif result:
                    results.append(result)
            
            # Rate limiting between batches
            if i + max_concurrent < len(urls):
                await asyncio.sleep(self.config.get('research.rate_limit_delay', 1.5))
        
        self.logger.info(f"Bulk scraping completed: {len(results)} successful, {len(urls) - len(results)} failed")
        return results
    
    async def close(self):
        """Close the scraper and clean up resources"""
        if self.session and not self.session.closed:
            await self.session.close()
            
        self.logger.info("Web Scraper closed")
    
    def __del__(self):
        """Cleanup when object is destroyed"""
        if hasattr(self, 'session') and self.session and not self.session.closed:
            # Can't await in __del__, so we just log
            self.logger.warning("Session not properly closed")