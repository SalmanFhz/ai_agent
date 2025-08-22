"""
Presentation Builder Tool for AI Research Agent
Creates PowerPoint presentations from extracted content and research data
"""

import os
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from datetime import datetime
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
import requests
from PIL import Image
import logging

logger = logging.getLogger(__name__)

@dataclass
class SlideContent:
    """Data class for slide content"""
    title: str
    content: List[str]
    slide_type: str  # 'title', 'bullet', 'two_column', 'image_text', 'comparison'
    image_url: Optional[str] = None
    notes: Optional[str] = None

@dataclass
class PresentationData:
    """Data class for complete presentation data"""
    title: str
    subtitle: str
    author: str
    slides: List[SlideContent]
    theme: str = 'modern'
    total_slides: int = 0

class PresentationBuilder:
    """Advanced presentation builder with multiple templates and layouts"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.presentation_config = config.get('presentation', {})
        self.output_config = config.get('output', {})
        
        # Presentation settings
        self.max_slides = self.presentation_config.get('max_slides', 20)
        self.default_template = self.presentation_config.get('default_template', 'modern')
        self.include_images = self.presentation_config.get('include_images', True)
        self.slide_layouts = self.presentation_config.get('slide_layouts', ['bullet', 'two_column'])
        
        # Output settings
        self.output_directory = self.output_config.get('output_directory', 'outputs')
        
        # Create output directory
        os.makedirs(self.output_directory, exist_ok=True)
        
        # Color schemes
        self.themes = {
            'modern': {
                'primary': RGBColor(41, 128, 185),      # Blue
                'secondary': RGBColor(52, 73, 94),      # Dark Blue-Gray
                'accent': RGBColor(231, 76, 60),        # Red
                'background': RGBColor(255, 255, 255),  # White
                'text': RGBColor(44, 62, 80)            # Dark Gray
            },
            'professional': {
                'primary': RGBColor(34, 49, 63),        # Navy
                'secondary': RGBColor(87, 96, 111),     # Gray
                'accent': RGBColor(0, 123, 191),        # Blue
                'background': RGBColor(255, 255, 255),  # White
                'text': RGBColor(33, 37, 41)            # Black
            },
            'creative': {
                'primary': RGBColor(155, 89, 182),      # Purple
                'secondary': RGBColor(52, 152, 219),    # Light Blue
                'accent': RGBColor(241, 196, 15),       # Yellow
                'background': RGBColor(255, 255, 255),  # White
                'text': RGBColor(44, 62, 80)            # Dark Gray
            }
        }
        
        logger.info("PresentationBuilder initialized")

    def create_presentation(self, research_data: Dict[str, Any], topic: str) -> str:
        """
        Create a complete presentation from research data
        
        Args:
            research_data: Dictionary containing research results
            topic: Main topic for the presentation
            
        Returns:
            Path to the created presentation file
        """
        logger.info(f"Creating presentation for topic: {topic}")
        
        try:
            # Analyze and structure the content
            presentation_data = self._analyze_research_data(research_data, topic)
            
            # Create the presentation
            prs = Presentation()
            
            # Apply theme
            theme_colors = self.themes.get(presentation_data.theme, self.themes['modern'])
            
            # Create slides
            self._create_title_slide(prs, presentation_data, theme_colors)
            self._create_content_slides(prs, presentation_data, theme_colors)
            self._create_conclusion_slide(prs, presentation_data, theme_colors)
            
            # Save presentation
            filename = self._generate_filename(topic)
            filepath = os.path.join(self.output_directory, filename)
            prs.save(filepath)
            
            logger.info(f"Presentation created successfully: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Failed to create presentation: {str(e)}")
            raise e

    def _analyze_research_data(self, research_data: Dict[str, Any], topic: str) -> PresentationData:
        """Analyze research data and structure it for presentation"""
        
        # Extract content from research data
        articles = research_data.get('articles', [])
        summaries = research_data.get('summaries', [])
        key_points = research_data.get('key_points', [])
        
        # Generate presentation structure
        slides = []
        
        # Overview slide
        if summaries:
            overview_content = self._create_overview_content(summaries)
            slides.append(SlideContent(
                title="Overview",
                content=overview_content,
                slide_type="bullet"
            ))
        
        # Key concepts slides
        if key_points:
            concept_slides = self._create_concept_slides(key_points)
            slides.extend(concept_slides)
        
        # Detailed content slides
        content_slides = self._create_detailed_slides(articles)
        slides.extend(content_slides)
        
        # Limit to max slides
        slides = slides[:self.max_slides-2]  # Reserve space for title and conclusion
        
        presentation_data = PresentationData(
            title=topic.title(),
            subtitle="Research Analysis and Insights",
            author="AI Research Agent",
            slides=slides,
            theme=self.default_template,
            total_slides=len(slides) + 2
        )
        
        return presentation_data

    def _create_overview_content(self, summaries: List[str]) -> List[str]:
        """Create overview content from summaries"""
        overview_points = []
        
        for summary in summaries[:5]:  # Max 5 summaries
            # Extract key sentence
            sentences = re.split(r'[.!?]+', summary)
            if sentences:
                key_sentence = sentences[0].strip()
                if len(key_sentence) > 20:
                    overview_points.append(key_sentence)
        
        return overview_points

    def _create_concept_slides(self, key_points: List[str]) -> List[SlideContent]:
        """Create slides for key concepts"""
        slides = []
        
        # Group key points by topic/theme
        grouped_points = self._group_related_points(key_points)
        
        for i, (theme, points) in enumerate(grouped_points.items()):
            if i >= 3:  # Limit concept slides
                break
                
            slides.append(SlideContent(
                title=f"Key Concept: {theme}",
                content=points[:6],  # Max 6 points per slide
                slide_type="bullet"
            ))
        
        return slides

    def _create_detailed_slides(self, articles: List[Dict]) -> List[SlideContent]:
        """Create detailed content slides from articles"""
        slides = []
        
        for article in articles[:8]:  # Max 8 articles
            title = article.get('title', 'Research Finding')
            content = article.get('summary', article.get('text', ''))
            
            if content:
                # Create bullet points from content
                bullet_points = self._extract_bullet_points(content)
                
                slide = SlideContent(
                    title=self._clean_title(title),
                    content=bullet_points,
                    slide_type="bullet",
                    notes=content[:500] + "..." if len(content) > 500 else content
                )
                slides.append(slide)
        
        return slides

    def _group_related_points(self, key_points: List[str]) -> Dict[str, List[str]]:
        """Group related key points by theme"""
        # Simple keyword-based grouping
        themes = {
            'Technology': ['technology', 'digital', 'AI', 'software', 'system', 'data'],
            'Business': ['business', 'market', 'economic', 'financial', 'revenue', 'cost'],
            'Science': ['research', 'study', 'analysis', 'scientific', 'experiment'],
            'Society': ['social', 'people', 'community', 'public', 'human', 'culture']
        }
        
        grouped = {theme: [] for theme in themes}
        
        for point in key_points:
            point_lower = point.lower()
            assigned = False
            
            for theme, keywords in themes.items():
                if any(keyword in point_lower for keyword in keywords):
                    grouped[theme].append(point)
                    assigned = True
                    break
            
            if not assigned:
                grouped['General'] = grouped.get('General', [])
                grouped['General'].append(point)
        
        # Remove empty themes
        return {k: v for k, v in grouped.items() if v}

    def _extract_bullet_points(self, content: str) -> List[str]:
        """Extract bullet points from content"""
        if not content:
            return []
        
        # Split into sentences
        sentences = re.split(r'[.!?]+', content)
        bullet_points = []
        
        for sentence in sentences[:6]:  # Max 6 bullets
            sentence = sentence.strip()
            if len(sentence) > 15 and len(sentence) < 150:
                # Clean up the sentence
                sentence = sentence.capitalize()
                if not sentence.endswith('.'):
                    sentence += '.'
                bullet_points.append(sentence)
        
        return bullet_points

    def _clean_title(self, title: str) -> str:
        """Clean and format slide titles"""
        # Remove extra characters and limit length
        title = re.sub(r'[^\w\s-]', '', title).strip()
        if len(title) > 50:
            title = title[:47] + '...'
        return title.title()

    def _create_title_slide(self, prs: Presentation, data: PresentationData, colors: Dict):
        """Create title slide"""
        # Use blank slide layout
        slide_layout = prs.slide_layouts[6]  # Blank layout
        slide = prs.slides.add_slide(slide_layout)
        
        # Add title
        title_box = slide.shapes.add_textbox(Inches(1), Inches(2), Inches(8), Inches(2))
        title_frame = title_box.text_frame
        title_frame.text = data.title
        
        # Format title
        title_para = title_frame.paragraphs[0]
        title_para.alignment = PP_ALIGN.CENTER
        title_run = title_para.runs[0]
        title_run.font.size = Pt(44)
        title_run.font.bold = True
        title_run.font.color.rgb = colors['primary']
        
        # Add subtitle
        subtitle_box = slide.shapes.add_textbox(Inches(1), Inches(4), Inches(8), Inches(1))
        subtitle_frame = subtitle_box.text_frame
        subtitle_frame.text = data.subtitle
        
        # Format subtitle
        subtitle_para = subtitle_frame.paragraphs[0]
        subtitle_para.alignment = PP_ALIGN.CENTER
        subtitle_run = subtitle_para.runs[0]
        subtitle_run.font.size = Pt(24)
        subtitle_run.font.color.rgb = colors['secondary']
        
        # Add author and date
        author_box = slide.shapes.add_textbox(Inches(1), Inches(6), Inches(8), Inches(1))
        author_frame = author_box.text_frame
        author_frame.text = f"{data.author} • {datetime.now().strftime('%B %Y')}"
        
        # Format author
        author_para = author_frame.paragraphs[0]
        author_para.alignment = PP_ALIGN.CENTER
        author_run = author_para.runs[0]
        author_run.font.size = Pt(16)
        author_run.font.color.rgb = colors['text']

    def _create_content_slides(self, prs: Presentation, data: PresentationData, colors: Dict):
        """Create content slides"""
        for slide_content in data.slides:
            if slide_content.slide_type == 'bullet':
                self._create_bullet_slide(prs, slide_content, colors)
            elif slide_content.slide_type == 'two_column':
                self._create_two_column_slide(prs, slide_content, colors)
            else:
                self._create_bullet_slide(prs, slide_content, colors)  # Default

    def _create_bullet_slide(self, prs: Presentation, content: SlideContent, colors: Dict):
        """Create a bullet point slide"""
        # Use title and content layout
        slide_layout = prs.slide_layouts[1]
        slide = prs.slides.add_slide(slide_layout)
        
        # Add title
        title = slide.shapes.title
        title.text = content.title
        
        # Format title
        title_para = title.text_frame.paragraphs[0]
        title_run = title_para.runs[0]
        title_run.font.size = Pt(32)
        title_run.font.bold = True
        title_run.font.color.rgb = colors['primary']
        
        # Add content
        if content.content:
            body = slide.placeholders[1]
            text_frame = body.text_frame
            
            # Clear existing text
            text_frame.clear()
            
            # Add bullet points
            for i, point in enumerate(content.content[:6]):  # Max 6 bullets
                if i == 0:
                    p = text_frame.paragraphs[0]
                else:
                    p = text_frame.add_paragraph()
                
                p.text = point
                p.level = 0
                
                # Format bullet point
                run = p.runs[0]
                run.font.size = Pt(18)
                run.font.color.rgb = colors['text']
        
        # Add notes if available
        if content.notes:
            slide.notes_slide.notes_text_frame.text = content.notes

    def _create_two_column_slide(self, prs: Presentation, content: SlideContent, colors: Dict):
        """Create a two-column slide"""
        # Use blank layout
        slide_layout = prs.slide_layouts[6]
        slide = prs.slides.add_slide(slide_layout)
        
        # Add title
        title_box = slide.shapes.add_textbox(Inches(1), Inches(0.5), Inches(8), Inches(1))
        title_frame = title_box.text_frame
        title_frame.text = content.title
        
        # Format title
        title_para = title_frame.paragraphs[0]
        title_run = title_para.runs[0]
        title_run.font.size = Pt(32)
        title_run.font.bold = True
        title_run.font.color.rgb = colors['primary']
        
        # Split content into two columns
        mid_point = len(content.content) // 2
        left_content = content.content[:mid_point]
        right_content = content.content[mid_point:]
        
        # Left column
        left_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(4), Inches(5))
        left_frame = left_box.text_frame
        
        for i, point in enumerate(left_content):
            if i == 0:
                p = left_frame.paragraphs[0]
            else:
                p = left_frame.add_paragraph()
            p.text = f"• {point}"
            run = p.runs[0]
            run.font.size = Pt(16)
            run.font.color.rgb = colors['text']
        
        # Right column
        right_box = slide.shapes.add_textbox(Inches(5), Inches(1.5), Inches(4), Inches(5))
        right_frame = right_box.text_frame
        
        for i, point in enumerate(right_content):
            if i == 0:
                p = right_frame.paragraphs[0]
            else:
                p = right_frame.add_paragraph()
            p.text = f"• {point}"
            run = p.runs[0]
            run.font.size = Pt(16)
            run.font.color.rgb = colors['text']

    def _create_conclusion_slide(self, prs: Presentation, data: PresentationData, colors: Dict):
        """Create conclusion slide"""
        slide_layout = prs.slide_layouts[1]
        slide = prs.slides.add_slide(slide_layout)
        
        # Add title
        title = slide.shapes.title
        title.text = "Key Takeaways"
        
        # Format title
        title_para = title.text_frame.paragraphs[0]
        title_run = title_para.runs[0]
        title_run.font.size = Pt(32)
        title_run.font.bold = True
        title_run.font.color.rgb = colors['primary']
        
        # Add summary points
        body = slide.placeholders[1]
        text_frame = body.text_frame
        text_frame.clear()
        
        # Generate conclusion points
        conclusion_points = [
            f"Comprehensive analysis of {data.title.lower()}",
            f"Key insights from {len(data.slides)} research areas",
            "Evidence-based findings and recommendations",
            "Further research opportunities identified"
        ]
        
        for i, point in enumerate(conclusion_points):
            if i == 0:
                p = text_frame.paragraphs[0]
            else:
                p = text_frame.add_paragraph()
            
            p.text = point
            p.level = 0
            
            # Format
            run = p.runs[0]
            run.font.size = Pt(20)
            run.font.color.rgb = colors['text']
        
        # Add thank you
        thanks_box = slide.shapes.add_textbox(Inches(1), Inches(6), Inches(8), Inches(1))
        thanks_frame = thanks_box.text_frame
        thanks_frame.text = "Thank You for Your Attention!"
        
        thanks_para = thanks_frame.paragraphs[0]
        thanks_para.alignment = PP_ALIGN.CENTER
        thanks_run = thanks_para.runs[0]
        thanks_run.font.size = Pt(24)
        thanks_run.font.bold = True
        thanks_run.font.color.rgb = colors['accent']

    def _generate_filename(self, topic: str) -> str:
        """Generate filename for presentation"""
        # Clean topic for filename
        clean_topic = re.sub(r'[^\w\s-]', '', topic)
        clean_topic = re.sub(r'[-\s]+', '_', clean_topic)
        
        # Add timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        return f"presentation_{clean_topic}_{timestamp}.pptx"

    def create_custom_presentation(self, slides_data: List[Dict], title: str, theme: str = None) -> str:
        """Create presentation from custom slide data"""
        theme = theme or self.default_template
        
        # Convert to SlideContent objects
        slides = []
        for slide_data in slides_data:
            slides.append(SlideContent(
                title=slide_data.get('title', ''),
                content=slide_data.get('content', []),
                slide_type=slide_data.get('type', 'bullet'),
                image_url=slide_data.get('image_url'),
                notes=slide_data.get('notes')
            ))
        
        # Create presentation data
        presentation_data = PresentationData(
            title=title,
            subtitle="Custom Research Presentation",
            author="AI Research Agent",
            slides=slides,
            theme=theme
        )
        
        # Create presentation
        prs = Presentation()
        theme_colors = self.themes.get(theme, self.themes['modern'])
        
        self._create_title_slide(prs, presentation_data, theme_colors)
        self._create_content_slides(prs, presentation_data, theme_colors)
        self._create_conclusion_slide(prs, presentation_data, theme_colors)
        
        # Save
        filename = self._generate_filename(title)
        filepath = os.path.join(self.output_directory, filename)
        prs.save(filepath)
        
        logger.info(f"Custom presentation created: {filepath}")
        return filepath

    def get_available_themes(self) -> List[str]:
        """Get list of available presentation themes"""
        return list(self.themes.keys())

    def get_presentation_stats(self, filepath: str) -> Dict[str, Any]:
        """Get statistics about a created presentation"""
        try:
            prs = Presentation(filepath)
            
            return {
                'total_slides': len(prs.slides),
                'file_size': os.path.getsize(filepath),
                'created_date': datetime.fromtimestamp(os.path.getctime(filepath)),
                'has_notes': any(slide.notes_slide.notes_text_frame.text for slide in prs.slides),
                'themes_used': 'custom'
            }
        except Exception as e:
            logger.error(f"Error getting presentation stats: {str(e)}")
            return {}

if __name__ == "__main__":
    # Test the presentation builder
    config = {
        'presentation': {
            'max_slides': 20,
            'default_template': 'modern',
            'include_images': True
        },
        'output': {
            'output_directory': 'test_outputs'
        }
    }
    
    builder = PresentationBuilder(config)
    
    # Test data
    research_data = {
        'articles': [
            {
                'title': 'Introduction to Machine Learning',
                'summary': 'Machine learning is a subset of artificial intelligence that enables computers to learn and make decisions from data without being explicitly programmed.'
            },
            {
                'title': 'Deep Learning Applications',
                'summary': 'Deep learning has revolutionized fields like computer vision, natural language processing, and speech recognition.'
            }
        ],
        'summaries': [
            'AI and ML are transforming industries worldwide.',
            'Key applications include healthcare, finance, and transportation.'
        ],
        'key_points': [
            'Machine learning algorithms learn from data',
            'Deep learning uses neural networks',
            'AI has significant business applications'
        ]
    }
    
    try:
        filepath = builder.create_presentation(research_data, "Artificial Intelligence Overview")
        print(f"✓ Test presentation created: {filepath}")
        
        stats = builder.get_presentation_stats(filepath)
        print(f"Presentation stats: {stats}")
        
    except Exception as e:
        print(f"✗ Test failed: {str(e)}")