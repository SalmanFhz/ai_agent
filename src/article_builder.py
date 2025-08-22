# article_builder.py
import requests
from bs4 import BeautifulSoup
from newspaper import Article
from urllib.parse import urljoin, urlparse
import re
from typing import List, Dict, Optional, Tuple
import time
from datetime import datetime
import json

class ArticleBuilder:
    def __init__(self, max_articles: int = 10, timeout: int = 10):
        """Initialize the article builder"""
        self.max_articles = max_articles
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        
        # Content quality filters
        self.min_word_count = 100
        self.max_word_count = 5000
        
    def search_articles(self, query: str, sources: List[str] = None) -> List[Dict]:
        """Search for articles using DuckDuckGo and other sources"""
        from ddgs import DDGS
        
        articles = []
        
        try:
            # Search with DuckDuckGo
            with DDGS() as ddgs:
                results = ddgs.text(
                    query, 
                    max_results=self.max_articles,
                    timelimit='m'  # Last month
                )
                
                for result in results:
                    article_info = {
                        'title': result.get('title', ''),
                        'url': result.get('href', ''),
                        'snippet': result.get('body', ''),
                        'source': self._extract_domain(result.get('href', '')),
                        'search_engine': 'duckduckgo'
                    }
                    articles.append(article_info)
                    
        except Exception as e:
            print(f"Error searching articles: {e}")
        
        return articles
    
    def extract_article_content(self, url: str) -> Dict:
        """Extract full content from a single article"""
        try:
            # Method 1: Try newspaper3k first (better for news articles)
            article = Article(url)
            article.download()
            article.parse()
            
            if article.text and len(article.text.split()) >= self.min_word_count:
                return {
                    'url': url,
                    'title': article.title,
                    'content': article.text,
                    'authors': article.authors,
                    'publish_date': article.publish_date,
                    'summary': article.summary if hasattr(article, 'summary') else '',
                    'word_count': len(article.text.split()),
                    'extraction_method': 'newspaper3k',
                    'images': article.images,
                    'success': True
                }
        except Exception as e:
            print(f"Newspaper3k failed for {url}: {e}")
        
        # Method 2: Fallback to BeautifulSoup
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove unwanted elements
            for element in soup(['script', 'style', 'nav', 'footer', 'aside', 'advertisement']):
                element.decompose()
            
            # Try different content selectors
            content = self._extract_main_content(soup)
            title = self._extract_title(soup)
            
            if content and len(content.split()) >= self.min_word_count:
                return {
                    'url': url,
                    'title': title,
                    'content': content,
                    'authors': [],
                    'publish_date': None,
                    'summary': content[:300] + "..." if len(content) > 300 else content,
                    'word_count': len(content.split()),
                    'extraction_method': 'beautifulsoup',
                    'images': self._extract_images(soup, url),
                    'success': True
                }
                
        except Exception as e:
            print(f"BeautifulSoup failed for {url}: {e}")
        
        return {
            'url': url,
            'success': False,
            'error': 'Content extraction failed'
        }
    
    def process_multiple_articles(self, urls: List[str]) -> List[Dict]:
        """Process multiple articles with rate limiting"""
        articles = []
        
        for i, url in enumerate(urls):
            print(f"Processing article {i+1}/{len(urls)}: {url}")
            
            article_data = self.extract_article_content(url)
            if article_data['success']:
                articles.append(article_data)
            
            # Rate limiting - be respectful
            if i < len(urls) - 1:
                time.sleep(1)
        
        return articles
    
    def research_topic(self, topic: str, max_articles: int = None) -> Dict:
        """Complete research pipeline for a topic"""
        if max_articles:
            self.max_articles = max_articles
            
        print(f"🔍 Starting research on: {topic}")
        
        # Step 1: Search for articles
        search_results = self.search_articles(topic)
        print(f"📰 Found {len(search_results)} potential articles")
        
        # Step 2: Extract URLs
        urls = [article['url'] for article in search_results if article.get('url')]
        
        # Step 3: Extract full content
        articles = self.process_multiple_articles(urls[:self.max_articles])
        successful_articles = [a for a in articles if a.get('success')]
        
        print(f"✅ Successfully extracted {len(successful_articles)} articles")
        
        # Step 4: Structure the research data
        research_data = self._structure_research_data(topic, successful_articles)
        
        return research_data
    
    def _structure_research_data(self, topic: str, articles: List[Dict]) -> Dict:
        """Structure extracted articles into research format for presentation"""
        
        # Combine all article content
        all_content = "\n\n".join([article['content'] for article in articles])
        
        # Extract key information (this would typically use LLM)
        research_data = {
            'topic': topic,
            'research_date': datetime.now().isoformat(),
            'sources_count': len(articles),
            'total_word_count': sum([a['word_count'] for a in articles]),
            'sources': [
                {
                    'title': a['title'],
                    'url': a['url'],
                    'word_count': a['word_count'],
                    'extraction_method': a['extraction_method']
                } for a in articles
            ],
            'raw_content': all_content,
            
            # Structured content (would be processed by LLM in real implementation)
            'introduction': self._extract_introduction_points(all_content),
            'main_points': self._extract_main_points(all_content, topic),
            'pros_cons': self._extract_pros_cons(all_content),
            'conclusion': self._extract_conclusion_points(all_content),
            'key_statistics': self._extract_statistics(all_content),
            'images': self._collect_images(articles)
        }
        
        return research_data
    
    def _extract_main_content(self, soup: BeautifulSoup) -> str:
        """Extract main content using various selectors"""
        
        # Try common content selectors in order of preference
        selectors = [
            'article',
            '.post-content', '.entry-content', '.article-content',
            '.content', '.main-content', '.post-body',
            'main', '.story-body', '.article-body'
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            if elements:
                content = ' '.join([elem.get_text(strip=True) for elem in elements])
                if len(content.split()) >= self.min_word_count:
                    return self._clean_content(content)
        
        # Fallback: try to find largest text block
        paragraphs = soup.find_all('p')
        content = ' '.join([p.get_text(strip=True) for p in paragraphs])
        
        return self._clean_content(content) if content else ""
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract article title"""
        # Try various title selectors
        for selector in ['h1', 'title', '.post-title', '.entry-title', '.article-title']:
            element = soup.select_one(selector)
            if element:
                title = element.get_text(strip=True)
                if title and len(title) > 10:
                    return title
        
        return "Untitled Article"
    
    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract image URLs from article"""
        images = []
        img_tags = soup.find_all('img')
        
        for img in img_tags[:5]:  # Limit to 5 images
            src = img.get('src') or img.get('data-src')
            if src:
                # Convert relative URLs to absolute
                full_url = urljoin(base_url, src)
                images.append(full_url)
        
        return images
    
    def _clean_content(self, content: str) -> str:
        """Clean extracted content"""
        # Remove extra whitespace
        content = re.sub(r'\s+', ' ', content)
        
        # Remove common noise
        noise_patterns = [
            r'Share this article.*?$',
            r'Subscribe to.*?$',
            r'Follow us on.*?$',
            r'Advertisement\s*',
            r'Cookie policy.*?$'
        ]
        
        for pattern in noise_patterns:
            content = re.sub(pattern, '', content, flags=re.IGNORECASE)
        
        return content.strip()
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL"""
        try:
            return urlparse(url).netloc
        except:
            return "unknown"
    
    # Simple content analysis methods (in real implementation, these would use LLM)
    def _extract_introduction_points(self, content: str) -> List[str]:
        """Extract introduction points (simplified)"""
        sentences = content.split('.')[:5]  # First 5 sentences
        return [s.strip() + '.' for s in sentences if len(s.strip()) > 20]
    
    def _extract_main_points(self, content: str, topic: str) -> List[Dict]:
        """Extract main points (simplified)"""
        # This is a simplified version - in reality, you'd use LLM here
        paragraphs = content.split('\n')
        points = []
        
        for i, para in enumerate(paragraphs[:6]):  # Limit to 6 sections
            if len(para.strip()) > 100:
                points.append({
                    'title': f'{topic} - Key Aspect {i+1}',
                    'points': [
                        sentence.strip() 
                        for sentence in para.split('.')[:4] 
                        if len(sentence.strip()) > 20
                    ]
                })
        
        return points
    
    def _extract_pros_cons(self, content: str) -> Dict:
        """Extract pros and cons (simplified)"""
        # Look for advantage/benefit keywords
        advantage_keywords = ['advantage', 'benefit', 'positive', 'strength', 'pro']
        disadvantage_keywords = ['disadvantage', 'drawback', 'negative', 'weakness', 'con', 'challenge']
        
        sentences = [s.strip() for s in content.split('.') if len(s.strip()) > 20]
        
        pros = []
        cons = []
        
        for sentence in sentences:
            sentence_lower = sentence.lower()
            if any(keyword in sentence_lower for keyword in advantage_keywords):
                pros.append(sentence)
            elif any(keyword in sentence_lower for keyword in disadvantage_keywords):
                cons.append(sentence)
        
        return {
            'pros': pros[:5],  # Limit to 5
            'cons': cons[:5]   # Limit to 5
        }
    
    def _extract_conclusion_points(self, content: str) -> List[str]:
        """Extract conclusion points (simplified)"""
        # Look for conclusion indicators
        conclusion_keywords = ['conclusion', 'summary', 'in summary', 'overall', 'finally']
        sentences = content.split('.')
        
        conclusion_sentences = []
        for sentence in sentences[-10:]:  # Check last 10 sentences
            sentence_lower = sentence.lower().strip()
            if any(keyword in sentence_lower for keyword in conclusion_keywords):
                conclusion_sentences.append(sentence.strip())
        
        # If no conclusion found, use last few meaningful sentences
        if not conclusion_sentences:
            conclusion_sentences = [
                s.strip() for s in sentences[-5:] 
                if len(s.strip()) > 20
            ]
        
        return conclusion_sentences[:4]  # Limit to 4 points
    
    def _extract_statistics(self, content: str) -> List[str]:
        """Extract numerical statistics (simplified)"""
        # Look for patterns with numbers and percentages
        stat_pattern = r'(\d+(?:\.\d+)?)\s*(%|percent|million|billion|trillion|\$|dollars?)'
        matches = re.findall(stat_pattern, content, re.IGNORECASE)
        
        statistics = []
        for match in matches[:5]:  # Limit to 5
            number, unit = match
            # Find the sentence containing this statistic
            sentences = content.split('.')
            for sentence in sentences:
                if f"{number}" in sentence and unit.lower() in sentence.lower():
                    statistics.append(sentence.strip())
                    break
        
        return statistics
    
    def _collect_images(self, articles: List[Dict]) -> List[str]:
        """Collect all images from articles"""
        all_images = []
        for article in articles:
            if 'images' in article:
                all_images.extend(article['images'])
        
        return list(set(all_images))[:10]  # Remove duplicates, limit to 10
    
    def save_research_data(self, research_data: Dict, filename: str = None):
        """Save research data to JSON file"""
        if not filename:
            topic_clean = re.sub(r'[^\w\s]', '', research_data['topic'])
            topic_clean = re.sub(r'\s+', '_', topic_clean).lower()
            filename = f"research_{topic_clean}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(research_data, f, indent=2, ensure_ascii=False, default=str)
            print(f"💾 Research data saved to: {filename}")
            return filename
        except Exception as e:
            print(f"❌ Error saving research data: {e}")
            return None

# Example usage function
def research_and_build_presentation(topic: str, max_articles: int = 8) -> Tuple[Dict, str]:
    """Complete pipeline: research topic and build presentation"""
    
    # Step 1: Research the topic
    article_builder = ArticleBuilder(max_articles=max_articles)
    research_data = article_builder.research_topic(topic)
    
    # Step 2: Save research data
    research_file = article_builder.save_research_data(research_data)
    
    # Step 3: Build presentation (import the presentation builder)
    from presentation_builder import create_presentation_from_research
    presentation_result = create_presentation_from_research(research_data, topic)
    
    return research_data, presentation_result

# Advanced features for better content extraction
class ContentAnalyzer:
    """Advanced content analysis using simple NLP techniques"""
    
    def __init__(self):
        # Common stopwords for filtering
        self.stopwords = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 
            'of', 'with', 'by', 'from', 'up', 'about', 'into', 'through', 'during',
            'before', 'after', 'above', 'below', 'between', 'among', 'is', 'are',
            'was', 'were', 'been', 'be', 'have', 'has', 'had', 'do', 'does', 'did'
        }
    
    def extract_key_terms(self, text: str, max_terms: int = 10) -> List[str]:
        """Extract key terms from text"""
        # Simple term frequency analysis
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        word_freq = {}
        
        for word in words:
            if word not in self.stopwords:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Return most frequent terms
        return sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:max_terms]
    
    def find_definitions(self, text: str, topic: str) -> List[str]:
        """Find definition-like sentences"""
        sentences = [s.strip() for s in text.split('.') if s.strip()]
        definitions = []
        
        definition_patterns = [
            f"{topic.lower()} is",
            f"{topic.lower()} refers to",
            f"{topic.lower()} means",
            "is defined as",
            "can be defined as",
            "is the process of",
            "is a method"
        ]
        
        for sentence in sentences:
            sentence_lower = sentence.lower()
            if any(pattern in sentence_lower for pattern in definition_patterns):
                if len(sentence) > 50 and len(sentence) < 200:  # Good definition length
                    definitions.append(sentence.strip() + '.')
        
        return definitions[:3]  # Return top 3 definitions
    
    def extract_examples(self, text: str) -> List[str]:
        """Extract example sentences"""
        sentences = [s.strip() for s in text.split('.') if s.strip()]
        examples = []
        
        example_patterns = [
            "for example",
            "such as",
            "including",
            "like",
            "instance",
            "case study",
            "real-world example"
        ]
        
        for sentence in sentences:
            sentence_lower = sentence.lower()
            if any(pattern in sentence_lower for pattern in example_patterns):
                if len(sentence) > 30:
                    examples.append(sentence.strip() + '.')
        
        return examples[:5]  # Return top 5 examples

# Enhanced ArticleBuilder with ContentAnalyzer
class EnhancedArticleBuilder(ArticleBuilder):
    """Enhanced version with better content analysis"""
    
    def __init__(self, max_articles: int = 10, timeout: int = 10):
        super().__init__(max_articles, timeout)
        self.analyzer = ContentAnalyzer()
    
    def _structure_research_data(self, topic: str, articles: List[Dict]) -> Dict:
        """Enhanced structuring with better content analysis"""
        
        # Combine all article content
        all_content = "\n\n".join([article['content'] for article in articles])
        
        # Use content analyzer for better extraction
        key_terms = self.analyzer.extract_key_terms(all_content)
        definitions = self.analyzer.find_definitions(all_content, topic)
        examples = self.analyzer.extract_examples(all_content)
        
        research_data = {
            'topic': topic,
            'research_date': datetime.now().isoformat(),
            'sources_count': len(articles),
            'total_word_count': sum([a['word_count'] for a in articles]),
            'sources': [
                {
                    'title': a['title'],
                    'url': a['url'],
                    'word_count': a['word_count'],
                    'extraction_method': a['extraction_method']
                } for a in articles
            ],
            'raw_content': all_content,
            
            # Enhanced structured content
            'key_terms': [term for term, freq in key_terms],
            'definitions': definitions,
            'examples': examples,
            'introduction': self._enhanced_introduction(all_content, topic, definitions),
            'main_points': self._enhanced_main_points(all_content, topic, key_terms),
            'pros_cons': self._extract_pros_cons(all_content),
            'conclusion': self._enhanced_conclusion(all_content, topic),
            'key_statistics': self._extract_statistics(all_content),
            'images': self._collect_images(articles)
        }
        
        return research_data
    
    def _enhanced_introduction(self, content: str, topic: str, definitions: List[str]) -> List[str]:
        """Enhanced introduction with definitions"""
        intro_points = []
        
        # Add the best definition if available
        if definitions:
            intro_points.append(definitions[0])
        
        # Add context about the topic
        sentences = [s.strip() + '.' for s in content.split('.') if s.strip()]
        
        # Look for sentences that introduce or contextualize the topic
        intro_patterns = [
            topic.lower(),
            'important',
            'significant',
            'growing',
            'emerging',
            'fundamental'
        ]
        
        for sentence in sentences[:20]:  # Check first 20 sentences
            sentence_lower = sentence.lower()
            if any(pattern in sentence_lower for pattern in intro_patterns):
                if len(sentence) > 40 and len(sentence) < 150:
                    intro_points.append(sentence)
                    
            if len(intro_points) >= 4:
                break
        
        return intro_points
    
    def _enhanced_main_points(self, content: str, topic: str, key_terms: List[Tuple]) -> List[Dict]:
        """Enhanced main points using key terms"""
        points = []
        paragraphs = [p.strip() for p in content.split('\n') if len(p.strip()) > 100]
        
        # Group content around key terms
        used_terms = set()
        for term, freq in key_terms[:6]:  # Top 6 terms
            if term in used_terms:
                continue
                
            used_terms.add(term)
            relevant_sentences = []
            
            for para in paragraphs:
                if term in para.lower():
                    sentences = [s.strip() for s in para.split('.') if s.strip()]
                    for sentence in sentences:
                        if term in sentence.lower() and len(sentence) > 30:
                            relevant_sentences.append(sentence + '.')
                            
                    if len(relevant_sentences) >= 3:
                        break
            
            if relevant_sentences:
                points.append({
                    'title': f'{topic}: {term.title()}',
                    'points': relevant_sentences[:4]
                })
        
        return points
    
    def _enhanced_conclusion(self, content: str, topic: str) -> List[str]:
        """Enhanced conclusion extraction"""
        conclusion_points = []
        sentences = [s.strip() for s in content.split('.') if s.strip()]
        
        # Look for conclusion indicators
        conclusion_keywords = [
            'conclusion', 'summary', 'in summary', 'overall', 'finally',
            'in conclusion', 'to conclude', 'therefore', 'thus', 'hence',
            'future', 'outlook', 'perspective', 'important to remember'
        ]
        
        # Check last third of content for conclusions
        last_third = sentences[-len(sentences)//3:]
        
        for sentence in last_third:
            sentence_lower = sentence.lower()
            if any(keyword in sentence_lower for keyword in conclusion_keywords):
                if len(sentence) > 30 and len(sentence) < 200:
                    conclusion_points.append(sentence + '.')
        
        # If no specific conclusions found, extract key insights
        if len(conclusion_points) < 3:
            insight_keywords = [
                'important', 'significant', 'key', 'essential', 'crucial',
                'must', 'should', 'need to', 'critical'
            ]
            
            for sentence in sentences[-20:]:  # Last 20 sentences
                sentence_lower = sentence.lower()
                if any(keyword in sentence_lower for keyword in insight_keywords):
                    if len(sentence) > 40 and len(sentence) < 180:
                        conclusion_points.append(sentence + '.')
        
        return conclusion_points[:5]  # Limit to 5 points

# Web scraping with Selenium for dynamic content
class WebScrapingTool:
    """Advanced web scraping tool with Selenium support"""
    
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.driver = None
    
    def setup_driver(self):
        """Setup Selenium WebDriver"""
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            
            options = Options()
            if self.headless:
                options.add_argument('--headless')
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
            
            self.driver = webdriver.Chrome(options=options)
            return True
            
        except Exception as e:
            print(f"Error setting up Selenium driver: {e}")
            return False
    
    def scrape_dynamic_content(self, url: str) -> Dict:
        """Scrape content from JavaScript-heavy sites"""
        if not self.driver and not self.setup_driver():
            return {'success': False, 'error': 'Failed to setup driver'}
        
        try:
            self.driver.get(url)
            
            # Wait for content to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            # Extract content
            title = self.driver.title
            
            # Try to find main content
            content_selectors = [
                'article', '.content', '.post-content', '.entry-content',
                'main', '.main-content', '.article-body'
            ]
            
            content = ""
            for selector in content_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        content = elements[0].text
                        break
                except:
                    continue
            
            # Fallback to body text
            if not content:
                content = self.driver.find_element(By.TAG_NAME, "body").text
            
            return {
                'url': url,
                'title': title,
                'content': content,
                'word_count': len(content.split()) if content else 0,
                'success': True,
                'extraction_method': 'selenium'
            }
            
        except Exception as e:
            return {
                'url': url,
                'success': False,
                'error': str(e)
            }
    
    def close_driver(self):
        """Close the Selenium driver"""
        if self.driver:
            self.driver.quit()
            self.driver = None

# Complete integration example
def create_complete_ai_agent_demo(topic: str):
    """Complete demo of the AI agent functionality"""
    
    print(f"🤖 AI Research Agent Starting...")
    print(f"📋 Topic: {topic}")
    print("="*50)
    
    # Step 1: Initialize components
    article_builder = EnhancedArticleBuilder(max_articles=8)
    
    # Step 2: Research the topic
    print("🔍 Phase 1: Researching topic...")
    research_data = article_builder.research_topic(topic)
    
    # Step 3: Save research data
    print("💾 Phase 2: Saving research data...")
    research_file = article_builder.save_research_data(research_data)
    
    # Step 4: Create presentation
    print("📊 Phase 3: Creating presentation...")
    from presentation_builder import create_presentation_from_research
    presentation_result = create_presentation_from_research(research_data, topic)
    
    # Step 5: Generate summary report
    print("📝 Phase 4: Generating summary...")
    
    summary = f"""
🎯 AI RESEARCH AGENT - COMPLETION REPORT
{'='*50}

📊 RESEARCH STATISTICS:
   • Topic: {research_data['topic']}
   • Articles Processed: {research_data['sources_count']}
   • Total Words Analyzed: {research_data['total_word_count']:,}
   • Key Terms Found: {len(research_data.get('key_terms', []))}
   • Definitions Extracted: {len(research_data.get('definitions', []))}

📁 OUTPUT FILES:
   • Research Data: {research_file}
   • {presentation_result}

🔑 KEY INSIGHTS:
"""
    
    # Add key terms
    if research_data.get('key_terms'):
        summary += "\n   • Key Terms: " + ", ".join(research_data['key_terms'][:5])
    
    # Add top definition
    if research_data.get('definitions'):
        summary += f"\n   • Definition: {research_data['definitions'][0][:100]}..."
    
    summary += f"\n\n✅ Research and presentation creation completed successfully!"
    
    print(summary)
    
    return {
        'research_data': research_data,
        'research_file': research_file,
        'presentation_result': presentation_result,
        'summary': summary
    }

# Command line interface
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        topic = " ".join(sys.argv[1:])
        result = create_complete_ai_agent_demo(topic)
        
    else:
        print("Usage: python article_builder.py <topic>")
        print("Example: python article_builder.py 'artificial intelligence'")
        print("Example: python article_builder.py 'blockchain technology'")
        print("Example: python article_builder.py 'machine learning applications'")