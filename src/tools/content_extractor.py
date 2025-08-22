"""
Content Extractor Tool for AI Research Agent
Extracts and processes content from web pages and articles
"""

import re
import time
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup, Tag
import logging

# Handle lxml.html.clean import issue
try:
    import newspaper
    from newspaper import Article
    NEWSPAPER_AVAILABLE = True
except ImportError as e:
    if "lxml.html.clean" in str(e):
        logger.warning("lxml.html.clean module issue. Install: pip install lxml[html_clean]")
        NEWSPAPER_AVAILABLE = False
    else:
        raise e

logger = logging.getLogger(__name__)

@dataclass
class ExtractedContent:
    """Data class for extracted content"""
    title: str
    text: str
    summary: str
    authors: List[str]
    publish_date: Optional[str]
    url: str
    keywords: List[str]
    images: List[str]
    links: List[str]
    word_count: int
    reading_time: int
    language: str = 'en'
    confidence_score: float = 0.0

class ContentExtractor:
    """Advanced content extraction with multiple methods and validation"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.research_config = config.get('research', {})
        self.content_config = config.get('content_analysis', {})
        
        # Content settings
        self.min_word_count = self.research_config.get('min_word_count', 100)
        self.max_word_count = self.research_config.get('max_word_count', 5000)
        self.timeout = self.research_config.get('timeout', 15)
        
        # Analysis settings
        self.max_key_terms = self.content_config.get('max_key_terms', 15)
        self.summary_length = self.content_config.get('summary_length', 300)
        
        # Request settings
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        logger.info("ContentExtractor initialized")

    def extract_content(self, url: str) -> Optional[ExtractedContent]:
        """
        Extract content from a URL using multiple methods
        
        Args:
            url: URL to extract content from
            
        Returns:
            ExtractedContent object or None if extraction fails
        """
        if not self._validate_url(url):
            logger.warning(f"Invalid URL: {url}")
            return None
            
        logger.info(f"Extracting content from: {url}")
        
        # Try newspaper3k first (best for articles)
        content = self._extract_with_newspaper(url)
        
        # Fallback to BeautifulSoup if newspaper fails
        if not content or content.word_count < self.min_word_count:
            logger.debug("Falling back to BeautifulSoup extraction")
            content = self._extract_with_bs4(url)
        
        # Validate and enhance content
        if content:
            content = self._enhance_content(content)
            
            if self._validate_content(content):
                logger.info(f"Successfully extracted content: {content.word_count} words")
                return content
            else:
                logger.warning(f"Content validation failed for: {url}")
        
        return None

    def _extract_with_newspaper(self, url: str) -> Optional[ExtractedContent]:
        """Extract content using newspaper3k library"""
        if not NEWSPAPER_AVAILABLE:
            logger.debug("Newspaper3k not available, skipping")
            return None
            
        try:
            article = Article(url, language='en')
            article.download()
            article.parse()
            article.nlp()
            
            # Calculate reading time (average 200 words per minute)
            reading_time = max(1, len(article.text.split()) // 200)
            
            content = ExtractedContent(
                title=article.title or '',
                text=article.text or '',
                summary=article.summary or '',
                authors=article.authors or [],
                publish_date=str(article.publish_date) if article.publish_date else None,
                url=url,
                keywords=article.keywords or [],
                images=article.images or [],
                links=[],  # Will be populated by enhancement
                word_count=len(article.text.split()) if article.text else 0,
                reading_time=reading_time,
                confidence_score=0.8  # High confidence for newspaper
            )
            
            return content
            
        except Exception as e:
            logger.debug(f"Newspaper extraction failed: {str(e)}")
            return None

    def _extract_with_bs4(self, url: str) -> Optional[ExtractedContent]:
        """Extract content using BeautifulSoup as fallback"""
        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract title
            title = self._extract_title(soup)
            
            # Extract main content
            text = self._extract_text_content(soup)
            
            # Extract metadata
            authors = self._extract_authors(soup)
            keywords = self._extract_keywords(soup, text)
            images = self._extract_images(soup, url)
            links = self._extract_links(soup, url)
            
            # Generate summary
            summary = self._generate_summary(text)
            
            # Calculate metrics
            word_count = len(text.split()) if text else 0
            reading_time = max(1, word_count // 200)
            
            content = ExtractedContent(
                title=title,
                text=text,
                summary=summary,
                authors=authors,
                publish_date=None,  # BS4 doesn't extract dates reliably
                url=url,
                keywords=keywords,
                images=images,
                links=links,
                word_count=word_count,
                reading_time=reading_time,
                confidence_score=0.6  # Lower confidence for BS4
            )
            
            return content
            
        except Exception as e:
            logger.debug(f"BeautifulSoup extraction failed: {str(e)}")
            return None

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract page title"""
        # Try multiple title sources
        title_selectors = [
            'h1',
            'title',
            '.entry-title',
            '.post-title',
            '.article-title',
            '[property="og:title"]',
            '[name="twitter:title"]'
        ]
        
        for selector in title_selectors:
            element = soup.select_one(selector)
            if element:
                if element.name == 'meta':
                    title = element.get('content', '').strip()
                else:
                    title = element.get_text().strip()
                
                if title and len(title) > 10:  # Minimum title length
                    return title
                    
        return "Untitled"

    def _extract_text_content(self, soup: BeautifulSoup) -> str:
        """Extract main text content"""
        # Remove unwanted elements
        for element in soup(['script', 'style', 'nav', 'header', 'footer', 
                           'aside', 'advertisement', '.ad', '.ads']):
            element.decompose()
        
        # Try content selectors in order of preference
        content_selectors = [
            'article',
            '.entry-content',
            '.post-content',
            '.content',
            '.main-content',
            '#content',
            '.article-body',
            '.story-body'
        ]
        
        for selector in content_selectors:
            element = soup.select_one(selector)
            if element:
                text = self._clean_text(element.get_text())
                if len(text.split()) >= self.min_word_count:
                    return text
        
        # Fallback to body content
        body = soup.find('body')
        if body:
            text = self._clean_text(body.get_text())
            return text
            
        return ""

    def _extract_authors(self, soup: BeautifulSoup) -> List[str]:
        """Extract author information"""
        authors = []
        
        author_selectors = [
            '[rel="author"]',
            '.author',
            '.byline',
            '[property="article:author"]',
            '[name="author"]'
        ]
        
        for selector in author_selectors:
            elements = soup.select(selector)
            for element in elements:
                if element.name == 'meta':
                    author = element.get('content', '').strip()
                else:
                    author = element.get_text().strip()
                
                if author and author not in authors:
                    authors.append(author)
                    
        return authors[:5]  # Limit to 5 authors

    def _extract_keywords(self, soup: BeautifulSoup, text: str) -> List[str]:
        """Extract keywords from meta tags and content"""
        keywords = []
        
        # Meta keywords
        meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
        if meta_keywords:
            keywords.extend([k.strip() for k in meta_keywords.get('content', '').split(',')])
        
        # Extract from text using simple frequency analysis
        if text:
            words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
            word_freq = {}
            
            # Count word frequency
            for word in words:
                if word not in ['the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can', 'had', 'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him', 'his', 'how', 'its', 'may', 'new', 'now', 'old', 'see', 'two', 'who', 'boy', 'did', 'don', 'end', 'few', 'got', 'man', 'men', 'old', 'put', 'say', 'she', 'too', 'use']:
                    word_freq[word] = word_freq.get(word, 0) + 1
            
            # Get top keywords
            top_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
            keywords.extend([word for word, freq in top_words[:self.max_key_terms] if freq > 2])
        
        return list(set(keywords))[:self.max_key_terms]

    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract image URLs"""
        images = []
        img_tags = soup.find_all('img')
        
        for img in img_tags:
            src = img.get('src') or img.get('data-src')
            if src:
                # Convert relative URLs to absolute
                full_url = urljoin(base_url, src)
                if self._is_valid_image_url(full_url):
                    images.append(full_url)
                    
        return list(set(images))[:10]  # Limit to 10 images

    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract internal and external links"""
        links = []
        a_tags = soup.find_all('a', href=True)
        
        for link in a_tags:
            href = link['href']
            full_url = urljoin(base_url, href)
            
            # Filter out non-HTTP links
            if full_url.startswith(('http://', 'https://')):
                links.append(full_url)
                
        return list(set(links))[:20]  # Limit to 20 links

    def _generate_summary(self, text: str) -> str:
        """Generate a simple extractive summary"""
        if not text or len(text.split()) < 50:
            return text
            
        sentences = re.split(r'[.!?]+', text)
        sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
        
        if not sentences:
            return text[:self.summary_length]
        
        # Take first few sentences up to summary length
        summary = ""
        for sentence in sentences[:5]:  # Max 5 sentences
            if len(summary + sentence) <= self.summary_length:
                summary += sentence + ". "
            else:
                break
                
        return summary.strip()

    def _clean_text(self, text: str) -> str:
        """Clean extracted text"""
        if not text:
            return ""
            
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove control characters
        text = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', text)
        
        # Remove excessive punctuation
        text = re.sub(r'[.]{3,}', '...', text)
        
        return text.strip()

    def _enhance_content(self, content: ExtractedContent) -> ExtractedContent:
        """Enhance extracted content with additional analysis"""
        if not content:
            return content
            
        # Improve summary if it's too short
        if not content.summary and content.text:
            content.summary = self._generate_summary(content.text)
        
        # Extract additional keywords if none found
        if not content.keywords and content.text:
            content.keywords = self._extract_keywords_from_text(content.text)
        
        # Calculate confidence score based on completeness
        score = 0.0
        if content.title: score += 0.2
        if content.text and len(content.text.split()) >= self.min_word_count: score += 0.4
        if content.summary: score += 0.1
        if content.authors: score += 0.1
        if content.keywords: score += 0.1
        if content.publish_date: score += 0.1
        
        content.confidence_score = min(score, 1.0)
        
        return content

    def _extract_keywords_from_text(self, text: str) -> List[str]:
        """Extract keywords from text using TF analysis"""
        if not text:
            return []
            
        words = re.findall(r'\b[A-Za-z]{4,}\b', text.lower())
        
        # Common stop words to exclude
        stop_words = {
            'this', 'that', 'with', 'have', 'will', 'from', 'they', 'been', 
            'were', 'said', 'each', 'which', 'their', 'time', 'would', 'there',
            'could', 'other', 'after', 'first', 'well', 'also', 'where', 'much'
        }
        
        # Filter and count words
        word_freq = {}
        for word in words:
            if word not in stop_words and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Return top keywords
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return [word for word, freq in sorted_words[:self.max_key_terms] if freq > 1]

    def _validate_content(self, content: ExtractedContent) -> bool:
        """Validate extracted content meets minimum requirements"""
        if not content:
            return False
            
        # Check minimum word count
        if content.word_count < self.min_word_count:
            logger.debug(f"Content too short: {content.word_count} words")
            return False
            
        # Check maximum word count
        if content.word_count > self.max_word_count:
            logger.debug(f"Content too long: {content.word_count} words")
            return False
            
        # Check if title exists
        if not content.title or len(content.title) < 5:
            logger.debug("No valid title found")
            return False
            
        # Check if text exists
        if not content.text or len(content.text.strip()) < 50:
            logger.debug("Insufficient text content")
            return False
            
        return True

    def _validate_url(self, url: str) -> bool:
        """Validate URL format and accessibility"""
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except:
            return False

    def _is_valid_image_url(self, url: str) -> bool:
        """Check if URL points to a valid image"""
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg'}
        parsed_url = urlparse(url)
        path_lower = parsed_url.path.lower()
        
        return any(path_lower.endswith(ext) for ext in image_extensions)

    def extract_multiple_urls(self, urls: List[str]) -> List[ExtractedContent]:
        """Extract content from multiple URLs"""
        results = []
        
        for url in urls:
            try:
                content = self.extract_content(url)
                if content:
                    results.append(content)
                    
                # Add delay to be respectful
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"Failed to extract from {url}: {str(e)}")
                continue
                
        logger.info(f"Successfully extracted content from {len(results)}/{len(urls)} URLs")
        return results

    def get_content_stats(self, content: ExtractedContent) -> Dict[str, Any]:
        """Get detailed statistics about extracted content"""
        if not content:
            return {}
            
        return {
            'word_count': content.word_count,
            'reading_time': content.reading_time,
            'character_count': len(content.text),
            'sentence_count': len(re.split(r'[.!?]+', content.text)),
            'paragraph_count': len(content.text.split('\n\n')),
            'keyword_count': len(content.keywords),
            'image_count': len(content.images),
            'link_count': len(content.links),
            'author_count': len(content.authors),
            'confidence_score': content.confidence_score,
            'has_summary': bool(content.summary),
            'has_date': bool(content.publish_date)
        }

if __name__ == "__main__":
    # Test the content extractor
    import json
    
    config = {
        'research': {
            'min_word_count': 100,
            'max_word_count': 5000,
            'timeout': 15
        },
        'content_analysis': {
            'max_key_terms': 10,
            'summary_length': 200
        }
    }
    
    extractor = ContentExtractor(config)
    
    # Test URL
    test_url = "https://en.wikipedia.org/wiki/Artificial_intelligence"
    
    print(f"Testing content extraction from: {test_url}")
    content = extractor.extract_content(test_url)
    
    if content:
        print(f"✓ Successfully extracted content!")
        print(f"Title: {content.title}")
        print(f"Word Count: {content.word_count}")
        print(f"Authors: {content.authors}")
        print(f"Keywords: {content.keywords[:5]}")  # First 5 keywords
        print(f"Summary: {content.summary[:200]}...")  # First 200 chars
        print(f"Confidence: {content.confidence_score}")
        
        # Print stats
        stats = extractor.get_content_stats(content)
        print(f"\nContent Statistics:")
        for key, value in stats.items():
            print(f"  {key}: {value}")
    else:
        print("✗ Content extraction failed")