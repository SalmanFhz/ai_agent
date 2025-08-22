# main_agent.py - Complete AI Agent Controller
import re
import json
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import os

class IntentClassifier:
    """Classify user intent to determine appropriate action"""
    
    def __init__(self):
        self.intent_patterns = {
            'search': [
                r'search for', r'find', r'look up', r'research', 
                r'information about', r'tell me about', r'what is',
                r'articles about', r'news about'
            ],
            'presentation': [
                r'create presentation', r'make presentation', r'presentation about',
                r'powerpoint', r'slides about', r'present', r'ppt',
                r'build presentation', r'generate presentation'
            ],
            'summary': [
                r'summarize', r'summary of', r'brief', r'overview',
                r'key points', r'main ideas'
            ],
            'comparison': [
                r'compare', r'difference between', r'vs', r'versus',
                r'pros and cons', r'advantages and disadvantages'
            ]
        }
    
    def classify_intent(self, user_input: str) -> Dict:
        """Classify user intent and extract topic"""
        user_input_lower = user_input.lower()
        
        # Check each intent pattern
        for intent, patterns in self.intent_patterns.items():
            for pattern in patterns:
                if re.search(pattern, user_input_lower):
                    topic = self._extract_topic(user_input, pattern)
                    return {
                        'intent': intent,
                        'topic': topic,
                        'confidence': 0.8,
                        'original_query': user_input
                    }
        
        # Default to search if no specific intent found
        return {
            'intent': 'search',
            'topic': user_input,
            'confidence': 0.5,
            'original_query': user_input
        }
    
    def _extract_topic(self, user_input: str, pattern: str) -> str:
        """Extract the main topic from user input"""
        # Remove the pattern and clean up
        topic = re.sub(pattern, '', user_input.lower()).strip()
        
        # Remove common words
        stop_words = {'the', 'a', 'an', 'about', 'on', 'for', 'me'}
        words = topic.split()
        filtered_words = [w for w in words if w not in stop_words]
        
        return ' '.join(filtered_words).strip() or user_input.strip()

class AIAgent:
    """Main AI Agent that coordinates all components"""
    
    def __init__(self, config: Dict = None):
        """Initialize the AI Agent"""
        self.config = config or self._default_config()
        self.intent_classifier = IntentClassifier()
        
        # Initialize components lazily to avoid import issues during startup
        self._article_builder = None
        self._presentation_builder = None
        
        # Session tracking
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.conversation_history = []
        
        # Create output directories
        self._setup_directories()
    
    def _default_config(self) -> Dict:
        """Default configuration"""
        return {
            'max_articles': 8,
            'timeout': 10,
            'output_dir': 'outputs',
            'cache_dir': 'cache',
            'save_research': True,
            'include_images': True,
            'presentation_template': 'modern'
        }
    
    def _setup_directories(self):
        """Create necessary directories"""
        for dir_name in ['outputs', 'cache', 'research_data']:
            os.makedirs(dir_name, exist_ok=True)
    
    @property
    def article_builder(self):
        """Lazy initialization of article builder"""
        if self._article_builder is None:
            from article_builder import EnhancedArticleBuilder
            self._article_builder = EnhancedArticleBuilder(
                max_articles=self.config['max_articles'],
                timeout=self.config['timeout']
            )
        return self._article_builder
    
    @property
    def presentation_builder(self):
        """Lazy initialization of presentation builder"""
        if self._presentation_builder is None:
            from presentation_builder import PresentationBuilder
            self._presentation_builder = PresentationBuilder()
        return self._presentation_builder
    
    def process_request(self, user_input: str) -> Dict:
        """Main entry point for processing user requests"""
        
        print(f"🤖 Processing: {user_input}")
        
        # Step 1: Classify intent
        intent_result = self.intent_classifier.classify_intent(user_input)
        print(f"🎯 Intent: {intent_result['intent']} | Topic: {intent_result['topic']}")
        
        # Step 2: Route to appropriate handler
        result = self._route_request(intent_result)
        
        # Step 3: Log conversation
        self._log_conversation(user_input, intent_result, result)
        
        return result
    
    def _route_request(self, intent_result: Dict) -> Dict:
        """Route request to appropriate handler based on intent"""
        
        intent = intent_result['intent']
        topic = intent_result['topic']
        
        try:
            if intent == 'presentation':
                return self._handle_presentation_request(topic)
            
            elif intent == 'search':
                return self._handle_search_request(topic)
            
            elif intent == 'summary':
                return self._handle_summary_request(topic)
            
            elif intent == 'comparison':
                return self._handle_comparison_request(topic)
            
            else:
                return self._handle_default_request(topic)
                
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'intent': intent,
                'topic': topic
            }
    
    def _handle_presentation_request(self, topic: str) -> Dict:
        """Handle presentation creation requests"""
        
        print("📊 Creating presentation...")
        
        # Step 1: Research the topic
        research_data = self.article_builder.research_topic(topic)
        
        if research_data['sources_count'] == 0:
            return {
                'success': False,
                'error': 'No articles found for this topic',
                'topic': topic,
                'intent': 'presentation'
            }
        
        # Step 2: Save research data if configured
        research_file = None
        if self.config['save_research']:
            research_file = self.article_builder.save_research_data(research_data)
        
        # Step 3: Create presentation
        from presentation_builder import create_presentation_from_research
        
        presentation_filename = f"outputs/presentation_{topic.replace(' ', '_')}_{self.session_id}.pptx"
        
        # Customize presentation creation
        builder = self.presentation_builder
        
        # Title slide
        builder.create_title_slide(
            title=f"Understanding {topic.title()}",
            subtitle="A Comprehensive Research-Based Overview",
            author="AI Research Agent"
        )
        
        # Add content based on research
        self._build_presentation_content(builder, research_data, topic)
        
        # Save presentation
        presentation_result = builder.save_presentation(presentation_filename)
        
        return {
            'success': True,
            'intent': 'presentation',
            'topic': topic,
            'presentation_file': presentation_filename,
            'research_file': research_file,
            'sources_count': research_data['sources_count'],
            'total_words': research_data['total_word_count'],
            'slide_count': builder.get_slide_count(),
            'key_terms': research_data.get('key_terms', [])[:5],
            'message': f"✅ Presentation created successfully! ({builder.get_slide_count()} slides)"
        }
    
    def _handle_search_request(self, topic: str) -> Dict:
        """Handle search/research requests"""
        
        print("🔍 Searching for information...")
        
        # Perform research
        research_data = self.article_builder.research_topic(topic)
        
        if research_data['sources_count'] == 0:
            return {
                'success': False,
                'error': 'No articles found for this topic',
                'topic': topic,
                'intent': 'search'
            }
        
        # Create a concise summary
        summary = self._create_research_summary(research_data)
        
        return {
            'success': True,
            'intent': 'search',
            'topic': topic,
            'summary': summary,
            'sources_count': research_data['sources_count'],
            'key_terms': research_data.get('key_terms', [])[:8],
            'definitions': research_data.get('definitions', [])[:2],
            'examples': research_data.get('examples', [])[:3],
            'sources': research_data['sources'],
            'message': f"✅ Found information from {research_data['sources_count']} sources"
        }
    
    def _handle_summary_request(self, topic: str) -> Dict:
        """Handle summary requests"""
        
        print("📝 Creating summary...")
        
        # Research and create focused summary
        research_data = self.article_builder.research_topic(topic)
        
        if research_data['sources_count'] == 0:
            return {
                'success': False,
                'error': 'No articles found for this topic',
                'topic': topic,
                'intent': 'summary'
            }
        
        # Create structured summary
        summary = {
            'overview': research_data.get('definitions', ['No definition found'])[0] if research_data.get('definitions') else 'No definition found',
            'key_points': [point['title'] for point in research_data.get('main_points', [])][:5],
            'important_facts': research_data.get('key_statistics', [])[:3],
            'examples': research_data.get('examples', [])[:2],
            'conclusion': research_data.get('conclusion', [])[:2]
        }
        
        return {
            'success': True,
            'intent': 'summary',
            'topic': topic,
            'structured_summary': summary,
            'sources_count': research_data['sources_count'],
            'message': f"✅ Summary created from {research_data['sources_count']} sources"
        }
    
    def _handle_comparison_request(self, topic: str) -> Dict:
        """Handle comparison requests"""
        
        print("⚖️ Creating comparison...")
        
        # Research the topic
        research_data = self.article_builder.research_topic(topic)
        
        if research_data['sources_count'] == 0:
            return {
                'success': False,
                'error': 'No articles found for this topic',
                'topic': topic,
                'intent': 'comparison'
            }
        
        # Extract pros/cons and comparisons
        pros_cons = research_data.get('pros_cons', {'pros': [], 'cons': []})
        
        return {
            'success': True,
            'intent': 'comparison',
            'topic': topic,
            'advantages': pros_cons.get('pros', []),
            'disadvantages': pros_cons.get('cons', []),
            'sources_count': research_data['sources_count'],
            'message': f"✅ Comparison analysis completed from {research_data['sources_count']} sources"
        }
    
    def _handle_default_request(self, topic: str) -> Dict:
        """Handle default/fallback requests"""
        return self._handle_search_request(topic)
    
    def _build_presentation_content(self, builder, research_data: Dict, topic: str):
        """Build presentation content from research data"""
        
        # Introduction slide
        if research_data.get('definitions'):
            intro_content = [research_data['definitions'][0]]
            if research_data.get('key_terms'):
                intro_content.append(f"Key concepts: {', '.join(research_data['key_terms'][:4])}")
            builder.create_content_slide("What is " + topic.title() + "?", intro_content)
        
        # Main content slides
        main_points = research_data.get('main_points', [])
        for point in main_points[:5]:  # Limit to 5 main slides
            builder.create_content_slide(
                point.get('title', 'Key Point'),
                point.get('points', [])[:5]  # Limit to 5 points per slide
            )
        
        # Pros and cons slide
        pros_cons = research_data.get('pros_cons', {})
        if pros_cons.get('pros') and pros_cons.get('cons'):
            builder.create_comparison_slide(
                "Advantages vs Challenges",
                pros_cons.get('pros', [])[:5],
                pros_cons.get('cons', [])[:5]
            )
        
        # Examples slide
        examples = research_data.get('examples', [])
        if examples:
            builder.create_content_slide(
                "Real-World Examples",
                examples[:5]
            )
        
        # Statistics slide
        statistics = research_data.get('key_statistics', [])
        if statistics:
            builder.create_content_slide(
                "Key Statistics & Facts",
                statistics[:5]
            )
        
        # Conclusion slide
        conclusion = research_data.get('conclusion', [])
        if conclusion:
            builder.create_conclusion_slide(
                "Key Takeaways",
                conclusion[:5]
            )
        else:
            # Default conclusion
            builder.create_conclusion_slide()
    
    def _create_research_summary(self, research_data: Dict) -> str:
        """Create a text summary from research data"""
        
        summary_parts = []
        
        # Add definition
        if research_data.get('definitions'):
            summary_parts.append(f"Definition: {research_data['definitions'][0]}")
        
        # Add key points
        main_points = research_data.get('main_points', [])
        if main_points:
            summary_parts.append("\nKey Points:")
            for i, point in enumerate(main_points[:3], 1):
                summary_parts.append(f"{i}. {point.get('title', 'Key Point')}")
        
        # Add examples
        examples = research_data.get('examples', [])
        if examples:
            summary_parts.append(f"\nExample: {examples[0]}")
        
        # Add conclusion
        conclusions = research_data.get('conclusion', [])
        if conclusions:
            summary_parts.append(f"\nKey Insight: {conclusions[0]}")
        
        return '\n'.join(summary_parts)
    
    def _log_conversation(self, user_input: str, intent_result: Dict, result: Dict):
        """Log conversation for debugging and improvement"""
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'user_input': user_input,
            'intent': intent_result,
            'result': {
                'success': result.get('success', False),
                'intent': result.get('intent'),
                'topic': result.get('topic'),
                'message': result.get('message', '')
            }
        }
        
        self.conversation_history.append(log_entry)
        
        # Save to log file
        log_file = f"cache/conversation_log_{self.session_id}.json"
        try:
            with open(log_file, 'w') as f:
                json.dump(self.conversation_history, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save conversation log: {e}")
    
    def get_conversation_history(self) -> List[Dict]:
        """Get conversation history for this session"""
        return self.conversation_history
    
    def reset_session(self):
        """Reset the current session"""
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.conversation_history = []

# Enhanced CLI interface with better user interaction
class AIAgentCLI:
    """Command Line Interface for the AI Agent"""
    
    def __init__(self):
        self.agent = AIAgent()
        self.running = True
        
    def run(self):
        """Run the interactive CLI"""
        
        print("🤖 AI Research & Presentation Agent")
        print("=" * 50)
        print("I can help you with:")
        print("📊 Create presentations about any topic")
        print("🔍 Research and find information")
        print("📝 Generate summaries")
        print("⚖️  Compare pros and cons")
        print("\nType 'help' for commands or 'quit' to exit")
        print("=" * 50)
        
        while self.running:
            try:
                user_input = input("\n💬 You: ").strip()
                
                if not user_input:
                    continue
                
                if user_input.lower() in ['quit', 'exit', 'bye']:
                    self.running = False
                    print("👋 Goodbye! Thanks for using AI Research Agent!")
                    break
                
                if user_input.lower() == 'help':
                    self._show_help()
                    continue
                
                if user_input.lower() == 'history':
                    self._show_history()
                    continue
                
                if user_input.lower().startswith('config'):
                    self._handle_config(user_input)
                    continue
                
                # Process the request
                print("\n🤖 Agent: Working on your request...")
                result = self.agent.process_request(user_input)
                
                # Display results
                self._display_result(result)
                
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye! Thanks for using AI Research Agent!")
                break
            except Exception as e:
                print(f"\n❌ Error: {e}")
    
    def _show_help(self):
        """Show help information"""
        
        help_text = """
📚 AI RESEARCH AGENT - HELP
══════════════════════════════

🎯 WHAT I CAN DO:
  • Research any topic using web articles
  • Create PowerPoint presentations automatically
  • Generate summaries and key points
  • Compare pros and cons
  • Extract definitions and examples

💬 EXAMPLE COMMANDS:
  Presentations:
    "Create a presentation about artificial intelligence"
    "Make slides about blockchain technology"
    "Present information on climate change"
  
  Research:
    "Search for information about quantum computing"
    "Tell me about machine learning"
    "Research renewable energy"
  
  Summaries:
    "Summarize deep learning"
    "Give me key points about cryptocurrency"
    "Brief overview of space exploration"
  
  Comparisons:
    "Compare pros and cons of electric vehicles"
    "Advantages and disadvantages of remote work"

⚙️  COMMANDS:
  help     - Show this help
  history  - Show conversation history
  config   - Show current configuration
  quit     - Exit the program

📁 OUTPUT:
  • Presentations saved to 'outputs/' folder
  • Research data saved to 'research_data/' folder
  • Logs saved to 'cache/' folder
"""
        print(help_text)
    
    def _show_history(self):
        """Show conversation history"""
        
        history = self.agent.get_conversation_history()
        
        if not history:
            print("📝 No conversation history yet.")
            return
        
        print(f"\n📝 CONVERSATION HISTORY (Session: {self.agent.session_id})")
        print("=" * 60)
        
        for i, entry in enumerate(history, 1):
            timestamp = entry['timestamp'].split('T')[1].split('.')[0]  # Extract time
            intent = entry['intent']['intent']
            topic = entry['intent']['topic']
            success = "✅" if entry['result']['success'] else "❌"
            
            print(f"{i}. [{timestamp}] {success} {intent.upper()}: {topic}")
        
        print("=" * 60)
    
    def _handle_config(self, command: str):
        """Handle configuration commands"""
        
        if command == 'config':
            # Show current config
            print("\n⚙️  CURRENT CONFIGURATION:")
            print("=" * 30)
            for key, value in self.agent.config.items():
                print(f"{key}: {value}")
        else:
            print("Config modification not implemented yet.")
    
    def _display_result(self, result: Dict):
        """Display the result in a formatted way"""
        
        if not result.get('success'):
            print(f"\n❌ {result.get('error', 'Unknown error occurred')}")
            return
        
        intent = result.get('intent', 'unknown')
        
        if intent == 'presentation':
            self._display_presentation_result(result)
        elif intent == 'search':
            self._display_search_result(result)
        elif intent == 'summary':
            self._display_summary_result(result)
        elif intent == 'comparison':
            self._display_comparison_result(result)
        else:
            print(f"\n✅ {result.get('message', 'Task completed successfully')}")
    
    def _display_presentation_result(self, result: Dict):
        """Display presentation creation results"""
        
        print(f"\n🎉 PRESENTATION CREATED SUCCESSFULLY!")
        print("=" * 40)
        print(f"📋 Topic: {result['topic']}")
        print(f"📊 Slides: {result['slide_count']}")
        print(f"📚 Sources: {result['sources_count']} articles")
        print(f"📄 Words analyzed: {result['total_words']:,}")
        print(f"💾 File: {result['presentation_file']}")
        
        if result.get('key_terms'):
            print(f"🔑 Key terms: {', '.join(result['key_terms'])}")
        
        print(f"\n✅ {result['message']}")
    
    def _display_search_result(self, result: Dict):
        """Display search results"""
        
        print(f"\n🔍 RESEARCH RESULTS FOR: {result['topic'].upper()}")
        print("=" * 50)
        print(f"📚 Sources found: {result['sources_count']}")
        
        # Show definitions
        if result.get('definitions'):
            print(f"\n📖 DEFINITION:")
            for definition in result['definitions']:
                print(f"   {definition}")
        
        # Show key terms
        if result.get('key_terms'):
            print(f"\n🔑 KEY TERMS:")
            print(f"   {', '.join(result['key_terms'])}")
        
        # Show examples
        if result.get('examples'):
            print(f"\n💡 EXAMPLES:")
            for i, example in enumerate(result['examples'], 1):
                print(f"   {i}. {example}")
        
        # Show summary
        if result.get('summary'):
            print(f"\n📝 SUMMARY:")
            print(result['summary'])
        
        print(f"\n✅ {result['message']}")
    
    def _display_summary_result(self, result: Dict):
        """Display summary results"""
        
        summary = result.get('structured_summary', {})
        
        print(f"\n📝 SUMMARY: {result['topic'].upper()}")
        print("=" * 40)
        
        if summary.get('overview'):
            print(f"📖 OVERVIEW:")
            print(f"   {summary['overview']}")
        
        if summary.get('key_points'):
            print(f"\n🔑 KEY POINTS:")
            for i, point in enumerate(summary['key_points'], 1):
                print(f"   {i}. {point}")
        
        if summary.get('important_facts'):
            print(f"\n📊 IMPORTANT FACTS:")
            for i, fact in enumerate(summary['important_facts'], 1):
                print(f"   {i}. {fact}")
        
        if summary.get('examples'):
            print(f"\n💡 EXAMPLES:")
            for i, example in enumerate(summary['examples'], 1):
                print(f"   {i}. {example}")
        
        print(f"\n✅ {result['message']}")
    
    def _display_comparison_result(self, result: Dict):
        """Display comparison results"""
        
        print(f"\n⚖️  COMPARISON ANALYSIS: {result['topic'].upper()}")
        print("=" * 50)
        
        advantages = result.get('advantages', [])
        disadvantages = result.get('disadvantages', [])
        
        if advantages:
            print("✅ ADVANTAGES:")
            for i, advantage in enumerate(advantages, 1):
                print(f"   {i}. {advantage}")
        
        if disadvantages:
            print(f"\n❌ CHALLENGES/DISADVANTAGES:")
            for i, disadvantage in enumerate(disadvantages, 1):
                print(f"   {i}. {disadvantage}")
        
        if not advantages and not disadvantages:
            print("   No clear advantages/disadvantages found in the research.")
        
        print(f"\n✅ {result['message']}")

# Web interface using FastAPI (optional)
class AIAgentAPI:
    """REST API interface for the AI Agent"""
    
    def __init__(self):
        try:
            from fastapi import FastAPI, HTTPException
            from fastapi.responses import JSONResponse
            from pydantic import BaseModel
            
            self.app = FastAPI(title="AI Research Agent API")
            self.agent = AIAgent()
            self._setup_routes()
            
        except ImportError:
            print("FastAPI not installed. API interface not available.")
            self.app = None
    
    def _setup_routes(self):
        """Setup API routes"""
        
        @self.app.post("/process")
        async def process_request(request: dict):
            """Process a user request"""
            try:
                user_input = request.get('query', '')
                if not user_input:
                    raise HTTPException(status_code=400, detail="Query is required")
                
                result = self.agent.process_request(user_input)
                return JSONResponse(content=result)
                
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/history")
        async def get_history():
            """Get conversation history"""
            return JSONResponse(content=self.agent.get_conversation_history())
        
        @self.app.post("/reset")
        async def reset_session():
            """Reset the session"""
            self.agent.reset_session()
            return JSONResponse(content={"message": "Session reset successfully"})
    
    def run(self, host: str = "127.0.0.1", port: int = 8000):
        """Run the API server"""
        if not self.app:
            print("API not available. Install FastAPI: pip install fastapi uvicorn")
            return
            
        try:
            import uvicorn
            uvicorn.run(self.app, host=host, port=port)
        except ImportError:
            print("Uvicorn not installed. Install with: pip install uvicorn")

# Main execution
def main():
    """Main entry point"""
    import sys
    
    if len(sys.argv) > 1:
        # Command line mode
        if sys.argv[1] == '--api':
            # API mode
            api = AIAgentAPI()
            api.run()
        elif sys.argv[1] == '--single':
            # Single query mode
            if len(sys.argv) > 2:
                query = ' '.join(sys.argv[2:])
                agent = AIAgent()
                result = agent.process_request(query)
                print(json.dumps(result, indent=2))
            else:
                print("Usage: python main_agent.py --single <query>")
        else:
            # Direct query
            query = ' '.join(sys.argv[1:])
            agent = AIAgent()
            result = agent.process_request(query)
            print(json.dumps(result, indent=2))
    else:
        # Interactive CLI mode
        cli = AIAgentCLI()
        cli.run()

if __name__ == "__main__":
    main()