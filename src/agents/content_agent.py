"""
Content Agent - Handles content generation, analysis, and presentation creation
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass
from datetime import datetime
import json
import re

from ..tools.content_extractor import ContentExtractor
from ..tools.presentation_builder import PresentationBuilder
from ..utils.config import Config
from ..utils.logger import setup_logger


@dataclass
class ContentRequest:
    """Structure for content generation requests"""
    type: str  # 'summary', 'presentation', 'article', 'comparison'
    topic: str
    source_data: List[Dict[str, Any]]
    requirements: Dict[str, Any]
    style: str = 'professional'
    length: str = 'medium'  # short, medium, long


@dataclass
class ContentResult:
    """Structure for content generation results"""
    type: str
    topic: str
    content: Union[str, Dict[str, Any]]
    metadata: Dict[str, Any]
    sources_used: List[str]
    timestamp: datetime
    processing_time: float


class ContentAgent:
    """Agent responsible for content generation and presentation creation"""
    
    def __init__(self, config: Config):
        self.config = config
        self.logger = setup_logger(__name__)
        
        # Initialize tools
        self.content_extractor = ContentExtractor(config)
        self.presentation_builder = PresentationBuilder(config)
        
        # Content settings
        self.max_content_length = config.get('content_analysis.summary_length', 300)
        self.max_key_terms = config.get('content_analysis.max_key_terms', 15)
        self.max_slides = config.get('presentation.max_slides', 20)
        
        self.logger.info("Content Agent initialized")
    
    async def generate_content(self, request: ContentRequest) -> ContentResult:
        """
        Generate content based on request type and requirements
        
        Args:
            request: ContentRequest object with generation parameters
            
        Returns:
            ContentResult with generated content
        """
        start_time = datetime.now()
        self.logger.info(f"Generating {request.type} content for: {request.topic}")
        
        try:
            content = None
            metadata = {}
            sources_used = []
            
            # Route to appropriate content generation method
            if request.type == 'summary':
                content, metadata, sources_used = await self._generate_summary(request)
            elif request.type == 'presentation':
                content, metadata, sources_used = await self._generate_presentation(request)
            elif request.type == 'article':
                content, metadata, sources_used = await self._generate_article(request)
            elif request.type == 'comparison':
                content, metadata, sources_used = await self._generate_comparison(request)
            elif request.type == 'key_points':
                content, metadata, sources_used = await self._generate_key_points(request)
            else:
                raise ValueError(f"Unknown content type: {request.type}")
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            result = ContentResult(
                type=request.type,
                topic=request.topic,
                content=content,
                metadata=metadata,
                sources_used=sources_used,
                timestamp=start_time,
                processing_time=processing_time
            )
            
            self.logger.info(f"Content generated successfully in {processing_time:.2f}s")
            return result
            
        except Exception as e:
            self.logger.error(f"Content generation failed: {str(e)}")
            return self._create_error_result(request, start_time, str(e))
    
    async def _generate_summary(self, request: ContentRequest) -> tuple[str, Dict, List[str]]:
        """Generate a comprehensive summary"""
        if not request.source_data:
            return "No source data provided for summary.", {}, []
        
        # Combine content from all sources
        combined_content = []
        sources_used = []
        
        for article in request.source_data:
            if article.get('content'):
                combined_content.append(article['content'])
                sources_used.append(article.get('url', article.get('title', 'Unknown source')))
        
        # Determine target length based on request
        length_mapping = {
            'short': 150,
            'medium': 300,
            'long': 600
        }
        target_length = length_mapping.get(request.length, 300)
        
        # Generate summary
        full_content = '\n\n'.join(combined_content)
        summary = await self.content_extractor.generate_summary(
            full_content,
            request.topic,
            target_length=target_length
        )
        
        # Extract key statistics
        key_stats = self._extract_statistics(combined_content)
        
        metadata = {
            'word_count': len(summary.split()),
            'sources_count': len(sources_used),
            'key_statistics': key_stats,
            'style': request.style,
            'length_category': request.length
        }
        
        return summary, metadata, sources_used
    
    async def _generate_presentation(self, request: ContentRequest) -> tuple[Dict, Dict, List[str]]:
        """Generate a presentation with slides"""
        if not request.source_data:
            return {}, {}, []
        
        # Extract key information for slides
        slide_data = await self._prepare_slide_data(request)
        
        # Generate presentation
        presentation_data = await self.presentation_builder.create_presentation(
            title=request.topic,
            slide_data=slide_data,
            template=request.requirements.get('template', 'modern'),
            max_slides=request.requirements.get('max_slides', self.max_slides)
        )
        
        sources_used = [article.get('url', article.get('title', 'Unknown')) 
                       for article in request.source_data if article.get('content')]
        
        metadata = {
            'slide_count': presentation_data.get('slide_count', 0),
            'template': request.requirements.get('template', 'modern'),
            'includes_images': presentation_data.get('has_images', False),
            'sources_count': len(sources_used)
        }
        
        return presentation_data, metadata, sources_used
    
    async def _generate_article(self, request: ContentRequest) -> tuple[str, Dict, List[str]]:
        """Generate a detailed article"""
        if not request.source_data:
            return "No source data provided for article generation.", {}, []
        
        # Structure article content
        article_sections = await self._create_article_structure(request)
        
        # Generate introduction
        intro = await self._generate_introduction(request)
        
        # Generate main content sections
        sections_content = []
        for section in article_sections:
            section_content = await self._generate_section_content(section, request.source_data)
            sections_content.append(f"## {section['title']}\n\n{section_content}")
        
        # Generate conclusion
        conclusion = await self._generate_conclusion(request)
        
        # Combine all parts
        article = f"# {request.topic}\n\n{intro}\n\n" + "\n\n".join(sections_content) + f"\n\n## Conclusion\n\n{conclusion}"
        
        sources_used = [article.get('url', article.get('title', 'Unknown')) 
                       for article in request.source_data if article.get('content')]
        
        metadata = {
            'word_count': len(article.split()),
            'sections_count': len(sections_content),
            'sources_count': len(sources_used),
            'style': request.style,
            'has_conclusion': True
        }
        
        return article, metadata, sources_used
    
    async def _generate_comparison(self, request: ContentRequest) -> tuple[str, Dict, List[str]]:
        """Generate a comparison analysis"""
        comparison_items = request.requirements.get('compare_items', [])
        if len(comparison_items) < 2:
            return "At least two items are required for comparison.", {}, []
        
        # Extract relevant information for each item
        comparison_data = {}
        for item in comparison_items:
            comparison_data[item] = await self._extract_comparison_data(item, request.source_data)
        
        # Generate comparison sections
        comparison_text = f"# Comparison: {' vs '.join(comparison_items)}\n\n"
        
        # Overview section
        comparison_text += "## Overview\n\n"
        for item, data in comparison_data.items():
            comparison_text += f"**{item}**: {data.get('overview', 'No overview available')}\n\n"
        
        # Detailed comparison
        comparison_text += "## Detailed Comparison\n\n"
        comparison_aspects = request.requirements.get('aspects', ['Features', 'Advantages', 'Disadvantages'])
        
        for aspect in comparison_aspects:
            comparison_text += f"### {aspect}\n\n"
            for item, data in comparison_data.items():
                aspect_info = data.get(aspect.lower(), f"No {aspect.lower()} information available")
                comparison_text += f"**{item}**: {aspect_info}\n\n"
        
        # Summary table
        comparison_text += "## Summary\n\n"
        comparison_text += "| Aspect | " + " | ".join(comparison_items) + " |\n"
        comparison_text += "|" + "---|" * (len(comparison_items) + 1) + "\n"
        
        for aspect in comparison_aspects:
            row = f"| {aspect} |"
            for item in comparison_items:
                data = comparison_data[item].get(aspect.lower(), "N/A")[:50]
                row += f" {data} |"
            comparison_text += row + "\n"
        
        sources_used = [article.get('url', article.get('title', 'Unknown')) 
                       for article in request.source_data if article.get('content')]
        
        metadata = {
            'items_compared': len(comparison_items),
            'aspects_analyzed': len(comparison_aspects),
            'word_count': len(comparison_text.split()),
            'sources_count': len(sources_used)
        }
        
        return comparison_text, metadata, sources_used
    
    async def _generate_key_points(self, request: ContentRequest) -> tuple[List[str], Dict, List[str]]:
        """Generate key points from source data"""
        all_key_points = []
        sources_used = []
        
        for article in request.source_data:
            if article.get('key_points'):
                all_key_points.extend(article['key_points'])
                sources_used.append(article.get('url', article.get('title', 'Unknown')))
        
        # Remove duplicates and rank by importance
        unique_points = list(dict.fromkeys(all_key_points))
        
        # Limit to requested number
        max_points = request.requirements.get('max_points', self.max_key_terms)
        key_points = unique_points[:max_points]
        
        metadata = {
            'total_points': len(key_points),
            'sources_count': len(set(sources_used)),
            'original_points': len(all_key_points)
        }
        
        return key_points, metadata, list(set(sources_used))
    
    async def _prepare_slide_data(self, request: ContentRequest) -> List[Dict]:
        """Prepare data for slide generation"""
        slide_data = []
        
        # Title slide
        slide_data.append({
            'type': 'title',
            'title': request.topic,
            'subtitle': f"Research Summary - {datetime.now().strftime('%B %Y')}",
            'layout': 'title_slide'
        })
        
        # Overview slide
        if request.source_data:
            key_points = []
            for article in request.source_data[:3]:  # Top 3 articles
                if article.get('key_points'):
                    key_points.extend(article['key_points'][:2])  # 2 points per article
            
            slide_data.append({
                'type': 'bullet_points',
                'title': 'Overview',
                'content': key_points[:6],  # Max 6 overview points
                'layout': 'bullet'
            })
        
        # Content slides
        for i, article in enumerate(request.source_data[:5]):  # Max 5 content slides
            if article.get('content') and article.get('title'):
                slide_data.append({
                    'type': 'content',
                    'title': article['title'][:50] + ('...' if len(article['title']) > 50 else ''),
                    'content': article['content'][:300] + ('...' if len(article['content']) > 300 else ''),
                    'key_points': article.get('key_points', [])[:4],
                    'source': article.get('url', ''),
                    'layout': 'two_column'
                })
        
        # Summary slide
        summary_content = await self.content_extractor.generate_summary(
            '\n\n'.join([a.get('content', '') for a in request.source_data[:3]]),
            request.topic,
            target_length=200
        )
        
        slide_data.append({
            'type': 'summary',
            'title': 'Summary',
            'content': summary_content,
            'layout': 'bullet'
        })
        
        return slide_data
    
    def _extract_statistics(self, content_list: List[str]) -> Dict:
        """Extract numerical statistics from content"""
        stats = {}
        
        # Combine all content
        full_text = ' '.join(content_list)
        
        # Find numbers with units/context
        number_patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:percent|%)',
            r'(\d+(?:,\d{3})*)\s*(?:people|users|customers)',
            r'(\d+(?:\.\d+)?)\s*(?:billion|million|thousand)',
            r'(\d{4})\s*(?:year|annually)',
        ]
        
        for pattern in number_patterns:
            matches = re.findall(pattern, full_text, re.IGNORECASE)
            if matches:
                stats[f'pattern_{len(stats)}'] = matches[:3]  # Top 3 matches
        
        stats['total_word_count'] = len(full_text.split())
        stats['source_count'] = len(content_list)
        
        return stats
    
    async def _create_article_structure(self, request: ContentRequest) -> List[Dict]:
        """Create structure for article based on content"""
        # Default structure
        sections = [
            {'title': 'Introduction', 'type': 'intro'},
            {'title': 'Key Concepts', 'type': 'concepts'},
            {'title': 'Current State', 'type': 'current'},
            {'title': 'Future Implications', 'type': 'future'},
        ]
        
        # Customize based on topic
        topic_lower = request.topic.lower()
        if any(word in topic_lower for word in ['technology', 'ai', 'software', 'digital']):
            sections.insert(-1, {'title': 'Technical Implementation', 'type': 'technical'})
        
        if any(word in topic_lower for word in ['market', 'business', 'economy', 'industry']):
            sections.insert(-1, {'title': 'Market Analysis', 'type': 'market'})
        
        return sections
    
    async def _generate_introduction(self, request: ContentRequest) -> str:
        """Generate introduction for article"""
        # Use first article's content for context
        context = ""
        if request.source_data:
            context = request.source_data[0].get('content', '')[:500]
        
        intro = f"This comprehensive analysis explores {request.topic}, examining current trends, key developments, and future implications."
        
        if context:
            # Add context from research
            intro += f" Based on recent research and industry analysis, this topic has gained significant attention due to its potential impact and relevance."
        
        return intro
    
    async def _generate_section_content(self, section: Dict, source_data: List[Dict]) -> str:
        """Generate content for a specific section"""
        section_type = section['type']
        
        # Extract relevant content based on section type
        relevant_content = []
        for article in source_data:
            content = article.get('content', '')
            
            # Simple keyword matching for relevance
            if section_type == 'intro':
                relevant_content.append(content[:200])
            elif section_type == 'concepts':
                # Look for definitions and explanations
                sentences = content.split('.')
                for sentence in sentences:
                    if any(word in sentence.lower() for word in ['define', 'concept', 'means', 'refers to']):
                        relevant_content.append(sentence.strip() + '.')
            elif section_type == 'current':
                # Look for current state information
                sentences = content.split('.')
                for sentence in sentences:
                    if any(word in sentence.lower() for word in ['currently', 'today', 'now', 'recent']):
                        relevant_content.append(sentence.strip() + '.')
            elif section_type == 'future':
                # Look for future predictions
                sentences = content.split('.')
                for sentence in sentences:
                    if any(word in sentence.lower() for word in ['future', 'will', 'expect', 'predict', 'trend']):
                        relevant_content.append(sentence.strip() + '.')
        
        # Combine and summarize relevant content
        if relevant_content:
            combined = ' '.join(relevant_content[:3])  # Use top 3 relevant pieces
            return combined[:400] + ('...' if len(combined) > 400 else '')
        else:
            return f"Detailed analysis of {section['title'].lower()} aspects related to {request.topic}."
    
    async def _generate_conclusion(self, request: ContentRequest) -> str:
        """Generate conclusion for article"""
        conclusion = f"In conclusion, {request.topic} represents a significant area of development with far-reaching implications. "
        conclusion += "The research indicates ongoing evolution and growing importance in various sectors. "
        conclusion += "Continued monitoring and analysis will be essential to understand its full impact and potential."
        
        return conclusion
    
    async def _extract_comparison_data(self, item: str, source_data: List[Dict]) -> Dict:
        """Extract comparison data for a specific item"""
        item_data = {
            'overview': f'Overview of {item} not available',
            'features': f'Features of {item} not specified',
            'advantages': f'Advantages of {item} not listed',
            'disadvantages': f'Disadvantages of {item} not mentioned'
        }
        
        # Search through source data for item-specific information
        for article in source_data:
            content = article.get('content', '').lower()
            if item.lower() in content:
                # Extract relevant sentences
                sentences = article.get('content', '').split('.')
                for sentence in sentences:
                    sentence_lower = sentence.lower()
                    if item.lower() in sentence_lower:
                        if any(word in sentence_lower for word in ['advantage', 'benefit', 'pro']):
                            item_data['advantages'] = sentence.strip()
                        elif any(word in sentence_lower for word in ['disadvantage', 'drawback', 'con', 'problem']):
                            item_data['disadvantages'] = sentence.strip()
                        elif any(word in sentence_lower for word in ['feature', 'characteristic', 'capability']):
                            item_data['features'] = sentence.strip()
                        elif len(sentence.strip()) > 50:  # General overview
                            item_data['overview'] = sentence.strip()
        
        return item_data
    
    def _create_error_result(self, request: ContentRequest, start_time: datetime, error: str) -> ContentResult:
        """Create error result for failed content generation"""
        processing_time = (datetime.now() - start_time).total_seconds()
        
        return ContentResult(
            type=request.type,
            topic=request.topic,
            content=f"Content generation failed: {error}",
            metadata={'error': error, 'success': False},
            sources_used=[],
            timestamp=start_time,
            processing_time=processing_time
        )
    
    async def create_presentation_from_research(self, research_result, presentation_requirements: Dict = None) -> ContentResult:
        """Create a presentation from research results"""
        requirements = presentation_requirements or {}
        
        request = ContentRequest(
            type='presentation',
            topic=research_result.query,
            source_data=research_result.articles,
            requirements=requirements,
            style=requirements.get('style', 'professional'),
            length=requirements.get('length', 'medium')
        )
        
        return await self.generate_content(request)
    
    async def create_summary_from_research(self, research_result, summary_requirements: Dict = None) -> ContentResult:
        """Create a summary from research results"""
        requirements = summary_requirements or {}
        
        request = ContentRequest(
            type='summary',
            topic=research_result.query,
            source_data=research_result.articles,
            requirements=requirements,
            style=requirements.get('style', 'professional'),
            length=requirements.get('length', 'medium')
        )
        
        return await self.generate_content(request)