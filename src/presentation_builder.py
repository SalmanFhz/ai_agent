# presentation_builder.py
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
import requests
from io import BytesIO
from PIL import Image
import os
from typing import List, Dict, Optional

class PresentationBuilder:
    def __init__(self, template_path: Optional[str] = None):
        """Initialize the presentation builder with optional template"""
        if template_path and os.path.exists(template_path):
            self.prs = Presentation(template_path)
        else:
            self.prs = Presentation()  # Use default template
        
        # Define color scheme
        self.colors = {
            'primary': RGBColor(41, 128, 185),    # Blue
            'secondary': RGBColor(52, 73, 94),    # Dark blue-gray
            'accent': RGBColor(231, 76, 60),      # Red
            'text': RGBColor(44, 62, 80),         # Dark gray
            'light': RGBColor(236, 240, 241)      # Light gray
        }
    
    def create_title_slide(self, title: str, subtitle: str = "", author: str = "AI Generated"):
        """Create the title slide"""
        # Use title slide layout (usually layout 0)
        slide_layout = self.prs.slide_layouts[0]
        slide = self.prs.slides.add_slide(slide_layout)
        
        # Set title
        if slide.shapes.title:
            slide.shapes.title.text = title
            self._format_title_text(slide.shapes.title)
        
        # Set subtitle if placeholders exist
        if len(slide.placeholders) > 1:
            slide.placeholders[1].text = f"{subtitle}\n\n{author}"
            self._format_subtitle_text(slide.placeholders[1])
        
        return slide
    
    def create_content_slide(self, title: str, content: List[str], layout_type: str = "bullet"):
        """Create a content slide with bullet points or other layouts"""
        # Use content layout (usually layout 1)
        slide_layout = self.prs.slide_layouts[1]
        slide = self.prs.slides.add_slide(slide_layout)
        
        # Set title
        if slide.shapes.title:
            slide.shapes.title.text = title
            self._format_slide_title(slide.shapes.title)
        
        # Add content based on layout type
        if layout_type == "bullet":
            self._add_bullet_content(slide, content)
        elif layout_type == "two_column":
            self._add_two_column_content(slide, content)
        elif layout_type == "image_text":
            self._add_image_text_content(slide, content)
        
        return slide
    
    def create_section_slide(self, section_title: str, subtitle: str = ""):
        """Create a section divider slide"""
        slide_layout = self.prs.slide_layouts[2]  # Section header layout
        slide = self.prs.slides.add_slide(slide_layout)
        
        if slide.shapes.title:
            slide.shapes.title.text = section_title
            self._format_section_title(slide.shapes.title)
        
        if subtitle and len(slide.placeholders) > 1:
            slide.placeholders[1].text = subtitle
        
        return slide
    
    def create_comparison_slide(self, title: str, left_content: List[str], right_content: List[str]):
        """Create a comparison slide with two columns"""
        slide_layout = self.prs.slide_layouts[4]  # Two content layout
        slide = self.prs.slides.add_slide(slide_layout)
        
        if slide.shapes.title:
            slide.shapes.title.text = title
            self._format_slide_title(slide.shapes.title)
        
        # Left column
        left_placeholder = slide.placeholders[1]
        left_text_frame = left_placeholder.text_frame
        left_text_frame.clear()
        for item in left_content:
            p = left_text_frame.add_paragraph()
            p.text = f"• {item}"
            p.font.size = Pt(16)
        
        # Right column
        right_placeholder = slide.placeholders[2]
        right_text_frame = right_placeholder.text_frame
        right_text_frame.clear()
        for item in right_content:
            p = right_text_frame.add_paragraph()
            p.text = f"• {item}"
            p.font.size = Pt(16)
        
        return slide
    
    def add_image_slide(self, title: str, image_url: str, caption: str = ""):
        """Add a slide with an image"""
        slide_layout = self.prs.slide_layouts[6]  # Blank layout
        slide = self.prs.slides.add_slide(slide_layout)
        
        # Add title manually
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(9), Inches(1))
        title_frame = title_box.text_frame
        title_frame.text = title
        self._format_slide_title(title_box)
        
        try:
            # Download and add image
            response = requests.get(image_url, timeout=10)
            if response.status_code == 200:
                image_stream = BytesIO(response.content)
                slide.shapes.add_picture(image_stream, Inches(2), Inches(2), Inches(6), Inches(4.5))
                
                if caption:
                    caption_box = slide.shapes.add_textbox(Inches(2), Inches(6.8), Inches(6), Inches(0.5))
                    caption_frame = caption_box.text_frame
                    caption_frame.text = caption
                    caption_frame.paragraphs[0].font.size = Pt(12)
                    caption_frame.paragraphs[0].font.italic = True
        except Exception as e:
            print(f"Error adding image: {e}")
            # Add error text instead
            error_box = slide.shapes.add_textbox(Inches(2), Inches(3), Inches(6), Inches(2))
            error_frame = error_box.text_frame
            error_frame.text = f"Image unavailable\n({image_url})"
        
        return slide
    
    def create_conclusion_slide(self, title: str = "Conclusion", key_points: List[str] = None):
        """Create a conclusion slide"""
        slide_layout = self.prs.slide_layouts[1]
        slide = self.prs.slides.add_slide(slide_layout)
        
        if slide.shapes.title:
            slide.shapes.title.text = title
            self._format_slide_title(slide.shapes.title)
        
        if key_points:
            self._add_bullet_content(slide, key_points)
        else:
            # Default conclusion content
            default_content = [
                "Key concepts covered",
                "Important insights gained", 
                "Future considerations",
                "Questions for further exploration"
            ]
            self._add_bullet_content(slide, default_content)
        
        return slide
    
    def _add_bullet_content(self, slide, content: List[str]):
        """Add bullet point content to slide"""
        if len(slide.placeholders) > 1:
            content_placeholder = slide.placeholders[1]
            text_frame = content_placeholder.text_frame
            text_frame.clear()
            
            for i, item in enumerate(content):
                if i == 0:
                    p = text_frame.paragraphs[0]
                else:
                    p = text_frame.add_paragraph()
                
                p.text = item
                p.font.size = Pt(18)
                p.font.color.rgb = self.colors['text']
                p.space_after = Pt(12)
    
    def _add_two_column_content(self, slide, content: List[str]):
        """Add content in two columns"""
        mid_point = len(content) // 2
        left_content = content[:mid_point]
        right_content = content[mid_point:]
        
        # Left column
        left_box = slide.shapes.add_textbox(Inches(0.5), Inches(2), Inches(4), Inches(5))
        left_frame = left_box.text_frame
        for item in left_content:
            p = left_frame.add_paragraph()
            p.text = f"• {item}"
            p.font.size = Pt(16)
        
        # Right column  
        right_box = slide.shapes.add_textbox(Inches(5.5), Inches(2), Inches(4), Inches(5))
        right_frame = right_box.text_frame
        for item in right_content:
            p = right_frame.add_paragraph()
            p.text = f"• {item}"
            p.font.size = Pt(16)
    
    def _format_title_text(self, shape):
        """Format title slide text"""
        if shape.has_text_frame:
            for paragraph in shape.text_frame.paragraphs:
                paragraph.font.size = Pt(36)
                paragraph.font.bold = True
                paragraph.font.color.rgb = self.colors['primary']
                paragraph.alignment = PP_ALIGN.CENTER
    
    def _format_subtitle_text(self, shape):
        """Format subtitle text"""
        if shape.has_text_frame:
            for paragraph in shape.text_frame.paragraphs:
                paragraph.font.size = Pt(18)
                paragraph.font.color.rgb = self.colors['secondary']
                paragraph.alignment = PP_ALIGN.CENTER
    
    def _format_slide_title(self, shape):
        """Format slide title"""
        if shape.has_text_frame:
            for paragraph in shape.text_frame.paragraphs:
                paragraph.font.size = Pt(28)
                paragraph.font.bold = True
                paragraph.font.color.rgb = self.colors['primary']
    
    def _format_section_title(self, shape):
        """Format section title"""
        if shape.has_text_frame:
            for paragraph in shape.text_frame.paragraphs:
                paragraph.font.size = Pt(32)
                paragraph.font.bold = True
                paragraph.font.color.rgb = self.colors['accent']
                paragraph.alignment = PP_ALIGN.CENTER
    
    def add_chart_slide(self, title: str, chart_data: Dict):
        """Add a slide with a simple chart (placeholder for more complex charts)"""
        slide_layout = self.prs.slide_layouts[6]  # Blank layout
        slide = self.prs.slides.add_slide(slide_layout)
        
        # Add title
        title_box = slide.shapes.add_textbox(Inches(1), Inches(0.5), Inches(8), Inches(1))
        title_frame = title_box.text_frame
        title_frame.text = title
        self._format_slide_title(title_box)
        
        # Add chart data as text (simplified version)
        chart_box = slide.shapes.add_textbox(Inches(2), Inches(2), Inches(6), Inches(4))
        chart_frame = chart_box.text_frame
        
        for key, value in chart_data.items():
            p = chart_frame.add_paragraph()
            p.text = f"{key}: {value}"
            p.font.size = Pt(16)
        
        return slide
    
    def save_presentation(self, filename: str = "presentation.pptx"):
        """Save the presentation"""
        try:
            self.prs.save(filename)
            return f"Presentation saved as {filename}"
        except Exception as e:
            return f"Error saving presentation: {e}"
    
    def get_slide_count(self):
        """Get the current number of slides"""
        return len(self.prs.slides)

# Example usage and helper function
def create_presentation_from_research(research_data: Dict, topic: str) -> str:
    """Create a full presentation from research data"""
    
    builder = PresentationBuilder()
    
    # Title slide
    builder.create_title_slide(
        title=f"Understanding {topic}",
        subtitle="A Comprehensive Overview",
        author="AI Research Agent"
    )
    
    # Introduction slide
    if 'introduction' in research_data:
        builder.create_content_slide(
            title="Introduction", 
            content=research_data['introduction']
        )
    
    # Main content slides
    if 'main_points' in research_data:
        for i, section in enumerate(research_data['main_points']):
            builder.create_content_slide(
                title=section.get('title', f'Key Point {i+1}'),
                content=section.get('points', [])
            )
    
    # Comparison slide if applicable
    if 'pros_cons' in research_data:
        builder.create_comparison_slide(
            title="Advantages vs Challenges",
            left_content=research_data['pros_cons'].get('pros', []),
            right_content=research_data['pros_cons'].get('cons', [])
        )
    
    # Conclusion slide
    if 'conclusion' in research_data:
        builder.create_conclusion_slide(
            title="Key Takeaways",
            key_points=research_data['conclusion']
        )
    
    # Save presentation
    filename = f"{topic.replace(' ', '_').lower()}_presentation.pptx"
    result = builder.save_presentation(filename)
    
    return result