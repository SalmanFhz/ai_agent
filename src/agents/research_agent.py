"""
AI Research Agent - Coordinates research activities and data collection
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import json

from ..tools.search_engine import SearchEngine
from ..tools.web_scraper import WebScraper
from ..tools.content_extractor import ContentExtractor
from ..utils.config import Config
from ..utils.logger import setup_logger


@dataclass
class ResearchResult:
    """Structure for research results"""
    query: str
    articles: List[Dict[str, Any]]
    summary: str
    key_findings: List[str]
    sources: List[str]
    timestamp: datetime
    total_articles: int
    processing_time: float


class ResearchAgent:
    """Main research agent that coordinates all research activities"""
    
    def __init__(self, config: Config):
        self.config = config
        self.logger = setup_logger(__name__)
        
        # Initialize tools
        self.search_engine = SearchEngine(config)
        self.web_scraper = WebScraper(config)
        self.content_extractor = ContentExtractor(config)
        
        # Research settings
        self.max_articles = config.get('research.max_articles', 10)
        self.min_word_count = config.get('research.min_word_count', 100)
        self.max_word_count = config.get('research.max_word_count', 5000)
        self.timeout = config.get('research.timeout', 15)
        
        self.logger.info("Research Agent initialized")
    
    async def research_topic(self, query: str, focus_areas: Optional[List[str]] = None) -> ResearchResult:
        """
        Conduct comprehensive research on a given topic
        
        Args:
            query: Research query/topic
            focus_areas: Optional list of specific areas to focus on
            
        Returns:
            ResearchResult object with all findings
        """
        start_time = datetime.now()
        self.logger.info(f"Starting research on: {query}")
        
        try:
            # Step 1: Search for relevant URLs
            search_results = await self.search_engine.search_multiple_engines(
                query, 
                max_results=self.max_articles * 2  # Get more URLs to filter from
            )
            
            if not search_results:
                self.logger.warning(f"No search results found for: {query}")
                return self._create_empty_result(query, start_time)
            
            # Step 2: Scrape content from URLs
            scraped_articles = await self._scrape_articles(search_results)
            
            # Step 3: Extract and process content
            processed_articles = await self._process_articles(scraped_articles, query, focus_areas)
            
            # Step 4: Generate summary and key findings
            summary, key_findings = await self._analyze_research_data(processed_articles, query)
            
            # Step 5: Compile results
            processing_time = (datetime.now() - start_time).total_seconds()
            
            result = ResearchResult(
                query=query,
                articles=processed_articles,
                summary=summary,
                key_findings=key_findings,
                sources=[article['url'] for article in processed_articles],
                timestamp=start_time,
                total_articles=len(processed_articles),
                processing_time=processing_time
            )
            
            self.logger.info(f"Research completed: {len(processed_articles)} articles in {processing_time:.2f}s")
            
            # Save research data if configured
            if self.config.get('output.save_research_data', True):
                await self._save_research_data(result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Research failed for '{query}': {str(e)}")
            return self._create_empty_result(query, start_time, error=str(e))
    
    async def _scrape_articles(self, search_results: List[Dict]) -> List[Dict]:
        """Scrape content from search result URLs"""
        self.logger.info(f"Scraping {len(search_results)} URLs...")
        
        # Limit concurrent scraping
        concurrent_limit = self.config.get('performance.concurrent_requests', 3)
        scraped_articles = []
        
        # Process URLs in batches
        for i in range(0, len(search_results), concurrent_limit):
            batch = search_results[i:i + concurrent_limit]
            
            tasks = [
                self.web_scraper.scrape_url(result['url']) 
                for result in batch
            ]
            
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for j, result in enumerate(batch_results):
                if isinstance(result, Exception):
                    self.logger.warning(f"Failed to scrape {batch[j]['url']}: {str(result)}")
                elif result and result.get('content'):
                    # Add search metadata
                    result.update({
                        'search_title': batch[j].get('title', ''),
                        'search_snippet': batch[j].get('snippet', ''),
                        'search_rank': i + j + 1
                    })
                    scraped_articles.append(result)
            
            # Rate limiting
            if i + concurrent_limit < len(search_results):
                await asyncio.sleep(self.config.get('research.rate_limit_delay', 1.5))
        
        self.logger.info(f"Successfully scraped {len(scraped_articles)} articles")
        return scraped_articles
    
    async def _process_articles(self, articles: List[Dict], query: str, focus_areas: Optional[List[str]]) -> List[Dict]:
        """Process and filter scraped articles"""
        self.logger.info(f"Processing {len(articles)} articles...")
        
        processed_articles = []
        
        for article in articles:
            try:
                # Extract structured content
                extracted_content = await self.content_extractor.extract_article_content(
                    article, query, focus_areas
                )
                
                # Filter by word count
                word_count = len(extracted_content.get('content', '').split())
                if self.min_word_count <= word_count <= self.max_word_count:
                    processed_articles.append(extracted_content)
                else:
                    self.logger.debug(f"Filtered article (word count: {word_count}): {article.get('url', 'unknown')}")
                
            except Exception as e:
                self.logger.warning(f"Failed to process article {article.get('url', 'unknown')}: {str(e)}")
        
        # Sort by relevance score
        processed_articles.sort(key=lambda x: x.get('relevance_score', 0), reverse=True)
        
        # Limit to max_articles
        processed_articles = processed_articles[:self.max_articles]
        
        self.logger.info(f"Processed {len(processed_articles)} articles")
        return processed_articles
    
    async def _analyze_research_data(self, articles: List[Dict], query: str) -> tuple[str, List[str]]:
        """Analyze processed articles to generate summary and key findings"""
        if not articles:
            return "No relevant content found for analysis.", []
        
        # Collect all content for analysis
        all_content = []
        all_key_points = []
        
        for article in articles:
            all_content.append(article.get('content', ''))
            all_key_points.extend(article.get('key_points', []))
        
        # Generate summary using content extractor
        summary = await self.content_extractor.generate_summary(
            '\n\n'.join(all_content[:3]),  # Use top 3 articles for summary
            query,
            target_length=self.config.get('content_analysis.summary_length', 300)
        )
        
        # Extract key findings
        key_findings = await self.content_extractor.extract_key_findings(
            all_key_points,
            max_findings=self.config.get('content_analysis.max_key_terms', 15)
        )
        
        return summary, key_findings
    
    async def _save_research_data(self, result: ResearchResult):
        """Save research data to file"""
        try:
            import os
            research_dir = self.config.get('output.research_directory', 'research_data')
            os.makedirs(research_dir, exist_ok=True)
            
            timestamp = result.timestamp.strftime('%Y%m%d_%H%M%S')
            filename = f"{timestamp}_{result.query.replace(' ', '_')[:50]}.json"
            filepath = os.path.join(research_dir, filename)
            
            # Convert result to JSON-serializable format
            data = {
                'query': result.query,
                'summary': result.summary,
                'key_findings': result.key_findings,
                'sources': result.sources,
                'timestamp': result.timestamp.isoformat(),
                'total_articles': result.total_articles,
                'processing_time': result.processing_time,
                'articles': result.articles
            }
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Research data saved to: {filepath}")
            
        except Exception as e:
            self.logger.error(f"Failed to save research data: {str(e)}")
    
    def _create_empty_result(self, query: str, start_time: datetime, error: str = None) -> ResearchResult:
        """Create empty result for failed research"""
        processing_time = (datetime.now() - start_time).total_seconds()
        
        return ResearchResult(
            query=query,
            articles=[],
            summary=f"No results found for '{query}'" + (f". Error: {error}" if error else ""),
            key_findings=[],
            sources=[],
            timestamp=start_time,
            total_articles=0,
            processing_time=processing_time
        )
    
    async def get_research_history(self) -> List[Dict]:
        """Get history of previous research"""
        try:
            import os
            import glob
            
            research_dir = self.config.get('output.research_directory', 'research_data')
            if not os.path.exists(research_dir):
                return []
            
            history = []
            json_files = glob.glob(os.path.join(research_dir, '*.json'))
            
            for filepath in sorted(json_files, reverse=True)[:10]:  # Last 10 researches
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        history.append({
                            'query': data.get('query'),
                            'timestamp': data.get('timestamp'),
                            'total_articles': data.get('total_articles', 0),
                            'file': os.path.basename(filepath)
                        })
                except Exception as e:
                    self.logger.warning(f"Failed to read research file {filepath}: {str(e)}")
            
            return history
            
        except Exception as e:
            self.logger.error(f"Failed to get research history: {str(e)}")
            return []