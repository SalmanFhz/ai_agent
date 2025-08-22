"""
Search Engine Tool for AI Research Agent
Handles web searches using DuckDuckGo and other search engines
"""

import asyncio
import time
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from ddgs import DDGS
import requests
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)

@dataclass
class SearchResult:
    """Data class for search results"""
    title: str
    url: str
    snippet: str
    source: str
    relevance_score: float = 0.0
    publish_date: Optional[str] = None

class SearchEngine:
    """Advanced search engine with multiple providers and filtering"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.search_config = config.get('search', {})
        self.performance_config = config.get('performance', {})
        
        # Search settings
        self.max_results = self.search_config.get('max_results', 10)
        self.time_range = self.search_config.get('time_range', 'month')
        self.region = self.search_config.get('region', 'us-en')
        self.safe_search = self.search_config.get('safe_search', 'moderate')
        
        # Rate limiting
        self.rate_limit_delay = self.performance_config.get('rate_limit_delay', 1.5)
        self.concurrent_requests = self.performance_config.get('concurrent_requests', 3)
        self.retry_attempts = self.performance_config.get('retry_attempts', 3)
        self.retry_delay = self.performance_config.get('retry_delay', 2)
        
        # Initialize search engines
        self.engines = self.search_config.get('engines', ['duckduckgo'])
        self.ddgs = DDGS()
        
        logger.info(f"SearchEngine initialized with engines: {self.engines}")

    async def search(self, query: str, num_results: Optional[int] = None) -> List[SearchResult]:
        """
        Perform search across configured engines
        
        Args:
            query: Search query string
            num_results: Number of results to return (defaults to config)
            
        Returns:
            List of SearchResult objects
        """
        if not query.strip():
            logger.warning("Empty search query provided")
            return []
            
        num_results = num_results or self.max_results
        logger.info(f"Searching for: '{query}' (max {num_results} results)")
        
        all_results = []
        
        # Search with each configured engine
        for engine in self.engines:
            try:
                if engine.lower() == 'duckduckgo':
                    results = await self._search_duckduckgo(query, num_results)
                    all_results.extend(results)
                else:
                    logger.warning(f"Unsupported search engine: {engine}")
                    
            except Exception as e:
                logger.error(f"Error searching with {engine}: {str(e)}")
                continue
        
        # Remove duplicates and rank results
        unique_results = self._remove_duplicates(all_results)
        ranked_results = self._rank_results(unique_results, query)
        
        # Limit to requested number
        final_results = ranked_results[:num_results]
        
        logger.info(f"Search completed: {len(final_results)} results found")
        return final_results

    async def _search_duckduckgo(self, query: str, num_results: int) -> List[SearchResult]:
        """Search using DuckDuckGo"""
        results = []
        
        try:
            # Add rate limiting
            await asyncio.sleep(self.rate_limit_delay)
            
            # Perform search with retry logic
            ddg_results = await self._retry_search(query, num_results)
            
            for result in ddg_results:
                search_result = SearchResult(
                    title=result.get('title', ''),
                    url=result.get('href', ''),
                    snippet=result.get('body', ''),
                    source='duckduckgo',
                    publish_date=None  # DDG doesn't provide dates
                )
                results.append(search_result)
                
        except Exception as e:
            logger.error(f"DuckDuckGo search error: {str(e)}")
            
        return results

    async def _retry_search(self, query: str, num_results: int) -> List[Dict]:
        """Perform search with retry logic"""
        for attempt in range(self.retry_attempts):
            try:
                # Use DDGS text search
                results = list(self.ddgs.text(
                    query,
                    max_results=num_results,
                    region=self.region,
                    safesearch=self.safe_search,
                    timelimit=self.time_range
                ))
                return results
                
            except Exception as e:
                logger.warning(f"Search attempt {attempt + 1} failed: {str(e)}")
                if attempt < self.retry_attempts - 1:
                    await asyncio.sleep(self.retry_delay * (attempt + 1))
                else:
                    raise e
                    
        return []

    def _remove_duplicates(self, results: List[SearchResult]) -> List[SearchResult]:
        """Remove duplicate URLs from results"""
        seen_urls = set()
        unique_results = []
        
        for result in results:
            if result.url not in seen_urls:
                seen_urls.add(result.url)
                unique_results.append(result)
                
        logger.debug(f"Removed {len(results) - len(unique_results)} duplicates")
        return unique_results

    def _rank_results(self, results: List[SearchResult], query: str) -> List[SearchResult]:
        """Rank results by relevance to query"""
        query_words = set(query.lower().split())
        
        for result in results:
            score = 0.0
            
            # Title relevance (higher weight)
            title_words = set(result.title.lower().split())
            title_matches = len(query_words.intersection(title_words))
            score += title_matches * 2.0
            
            # Snippet relevance
            snippet_words = set(result.snippet.lower().split())
            snippet_matches = len(query_words.intersection(snippet_words))
            score += snippet_matches * 1.0
            
            # URL relevance (domain quality indicators)
            if any(domain in result.url.lower() for domain in [
                'wikipedia', 'edu', 'gov', 'org', 'research'
            ]):
                score += 0.5
                
            result.relevance_score = score
            
        # Sort by relevance score (descending)
        ranked_results = sorted(results, key=lambda x: x.relevance_score, reverse=True)
        
        logger.debug("Results ranked by relevance")
        return ranked_results

    def search_news(self, query: str, num_results: Optional[int] = None) -> List[SearchResult]:
        """Search for news articles specifically"""
        try:
            num_results = num_results or self.max_results
            
            # Use DDGS news search
            results = []
            ddg_news = list(self.ddgs.news(
                query,
                max_results=num_results,
                region=self.region,
                safesearch=self.safe_search,
                timelimit=self.time_range
            ))
            
            for result in ddg_news:
                search_result = SearchResult(
                    title=result.get('title', ''),
                    url=result.get('url', ''),
                    snippet=result.get('body', ''),
                    source='duckduckgo_news',
                    publish_date=result.get('date')
                )
                results.append(search_result)
                
            logger.info(f"News search completed: {len(results)} articles found")
            return results
            
        except Exception as e:
            logger.error(f"News search error: {str(e)}")
            return []

    def search_academic(self, query: str, num_results: Optional[int] = None) -> List[SearchResult]:
        """Search for academic content"""
        # Add academic-specific search terms
        academic_query = f"{query} site:edu OR site:scholar.google.com OR site:arxiv.org OR site:researchgate.net"
        
        # Use regular search but filter for academic sources
        results = asyncio.run(self.search(academic_query, num_results))
        
        # Filter for academic domains
        academic_results = []
        for result in results:
            if any(domain in result.url.lower() for domain in [
                'edu', 'scholar.google', 'arxiv.org', 'researchgate.net',
                'springer.com', 'sciencedirect.com', 'ieee.org'
            ]):
                result.source = 'academic'
                academic_results.append(result)
                
        logger.info(f"Academic search completed: {len(academic_results)} results found")
        return academic_results

    def get_search_suggestions(self, query: str) -> List[str]:
        """Get search suggestions for a query"""
        try:
            suggestions = list(self.ddgs.suggestions(query))
            logger.debug(f"Found {len(suggestions)} search suggestions")
            return suggestions[:10]  # Limit to top 10
            
        except Exception as e:
            logger.error(f"Error getting suggestions: {str(e)}")
            return []

    def validate_url(self, url: str) -> bool:
        """Validate if URL is accessible"""
        try:
            response = requests.head(url, timeout=5, allow_redirects=True)
            return response.status_code == 200
            
        except Exception as e:
            logger.debug(f"URL validation failed for {url}: {str(e)}")
            return False

    def get_search_stats(self) -> Dict[str, Any]:
        """Get search engine statistics"""
        return {
            'engines': self.engines,
            'max_results': self.max_results,
            'time_range': self.time_range,
            'region': self.region,
            'rate_limit_delay': self.rate_limit_delay
        }

# Utility functions
async def quick_search(query: str, max_results: int = 5) -> List[SearchResult]:
    """Quick search function for simple queries"""
    config = {
        'search': {
            'engines': ['duckduckgo'],
            'max_results': max_results,
            'time_range': 'month',
            'region': 'us-en'
        },
        'performance': {
            'rate_limit_delay': 1.0,
            'retry_attempts': 2
        }
    }
    
    engine = SearchEngine(config)
    return await engine.search(query, max_results)

if __name__ == "__main__":
    # Test the search engine
    import asyncio
    
    async def test_search():
        config = {
            'search': {
                'engines': ['duckduckgo'],
                'max_results': 5,
                'time_range': 'month'
            },
            'performance': {
                'rate_limit_delay': 1.0
            }
        }
        
        engine = SearchEngine(config)
        results = await engine.search("artificial intelligence")
        
        print(f"Found {len(results)} results:")
        for i, result in enumerate(results, 1):
            print(f"{i}. {result.title}")
            print(f"   URL: {result.url}")
            print(f"   Score: {result.relevance_score}")
            print()
    
    asyncio.run(test_search())