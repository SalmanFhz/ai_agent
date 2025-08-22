# src/main_agent.py - Main Agent Controller
import re
import json
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime
import os
import sys

# Add src to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.research_agent import ResearchAgent
from agents.content_agent import ContentAgent
from utils.config import Config
from utils.logger import Logger

class IntentClassifier:
    """Classify user intent and extract topics"""
    
    def __init__(self):
        self.intent_patterns = {
            'presentation': [
                r'create presentation', r'make presentation', r'presentation about',
                r'powerpoint', r'slides about', r'present', r'ppt',
                r'build presentation', r'generate presentation', r'make slides'
            ],
            'research': [
                r'search for', r'find', r'look up', r'research', 
                r'information about', r'tell me about', r'what is',
                r'articles about', r'news about', r'learn about'
            ],
            'summary': [
                r'summarize', r'summary of', r'brief', r'overview',
                r'key points', r'main ideas', r'explain', r'tldr'
            ],
            'comparison': [
                r'compare', r'difference between', r'vs', r'versus',
                r'pros and cons', r'advantages and disadvantages',
                r'benefits and drawbacks'
            ]
        }
    
    def classify(self, user_input: str) -> Dict[str, Any]:
        """Classify user intent and extract topic"""
        user_input_lower = user_input.lower().strip()
        
        # Check each intent pattern
        for intent, patterns in self.intent_patterns.items():
            for pattern in patterns:
                if re.search(pattern, user_input_lower):
                    topic = self._extract_topic(user_input, pattern)
                    confidence = 0.9 if len(topic.split()) > 1 else 0.7
                    
                    return {
                        'intent': intent,
                        'topic': topic,
                        'confidence': confidence,
                        'original_query': user_input
                    }
        
        # Default to research intent
        return {
            'intent': 'research',
            'topic': user_input,
            'confidence': 0.6,
            'original_query': user_input
        }
    
    def _extract_topic(self, user_input: str, matched_pattern: str) -> str:
        """Extract topic from user input"""
        # Remove the matched pattern
        topic = re.sub(matched_pattern, '', user_input.lower()).strip()
        
        # Clean up common words
        stop_words = {'the', 'a', 'an', 'about', 'on', 'for', 'me', 'of'}
        words = [w for w in topic.split() if w not in stop_words and len(w) > 1]
        
        cleaned_topic = ' '.join(words).strip()
        return cleaned_topic if cleaned_topic else user_input.strip()

class MainAgent:
    """Main AI Agent that coordinates all components"""
    
    def __init__(self, config_path: str = None):
        """Initialize the main agent"""
        # Load configuration
        self.config = Config(config_path)
        self.logger = Logger(self.config.get('logging', {}))
        
        # Initialize components
        self.intent_classifier = IntentClassifier()
        self.research_agent = ResearchAgent(self.config, self.logger)
        self.content_agent = ContentAgent(self.config, self.logger)
        
        # Session management
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.conversation_history = []
        
        # Setup directories
        self._setup_directories()
        
        self.logger.info(f"MainAgent initialized with session: {self.session_id}")
    
    def _setup_directories(self):
        """Create necessary directories"""
        dirs = [
            self.config.get('output.output_directory', 'outputs'),
            self.config.get('output.cache_directory', 'cache'),
            self.config.get('output.research_directory', 'research_data')
        ]
        
        for dir_path in dirs:
            os.makedirs(dir_path, exist_ok=True)
    
    async def process_request(self, user_input: str) -> Dict[str, Any]:
        """Main entry point for processing user requests"""
        
        self.logger.info(f"Processing request: {user_input}")
        
        try:
            # Step 1: Classify intent
            intent_result = self.intent_classifier.classify(user_input)
            self.logger.info(f"Intent classified: {intent_result['intent']} | Topic: {intent_result['topic']}")
            
            # Step 2: Route to appropriate handler
            result = await self._route_request(intent_result)
            
            # Step 3: Log conversation
            self._log_conversation(user_input, intent_result, result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error processing request: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    async def _route_request(self, intent_result: Dict[str, Any]) -> Dict[str, Any]:
        """Route request to appropriate handler"""
        
        intent = intent_result['intent']
        topic = intent_result['topic']
        
        if intent == 'presentation':
            return await self._handle_presentation_request(topic, intent_result)
        elif intent == 'research':
            return await self._handle_research_request(topic, intent_result)
        elif intent == 'summary':
            return await self._handle_summary_request(topic, intent_result)
        elif intent == 'comparison':
            return await self._handle_comparison_request(topic, intent_result)
        else:
            return await self._handle_research_request(topic, intent_result)
    
    async def _handle_presentation_request(self, topic: str, intent_result: Dict) -> Dict[str, Any]:
        """Handle presentation creation requests"""
        
        try:
            self.logger.info(f"Creating presentation for topic: {topic}")
            
            # Step 1: Research the topic
            research_result = await self.research_agent.research_topic(topic)
            
            if not research_result['success']:
                return {
                    'success': False,
                    'intent': 'presentation',
                    'topic': topic,
                    'error': research_result.get('error', 'Research failed')
                }
            
            # Step 2: Create presentation
            presentation_result = await self.content_agent.create_presentation(
                research_result['data'], topic
            )
            
            if not presentation_result['success']:
                return {
                    'success': False,
                    'intent': 'presentation',
                    'topic': topic,
                    'error': presentation_result.get('error', 'Presentation creation failed')
                }
            
            return {
                'success': True,
                'intent': 'presentation',
                'topic': topic,
                'presentation_file': presentation_result['file_path'],
                'research_file': research_result.get('file_path'),
                'sources_count': research_result['data'].get('sources_count', 0),
                'slide_count': presentation_result.get('slide_count', 0),
                'message': f"✅ Presentation created successfully! ({presentation_result.get('slide_count', 0)} slides)",
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error in presentation request: {str(e)}")
            return {
                'success': False,
                'intent': 'presentation',
                'topic': topic,
                'error': str(e)
            }
    
    async def _handle_research_request(self, topic: str, intent_result: Dict) -> Dict[str, Any]:
        """Handle research requests"""
        
        try:
            self.logger.info(f"Researching topic: {topic}")
            
            result = await self.research_agent.research_topic(topic)
            
            if not result['success']:
                return result
            
            research_data = result['data']
            
            # Create summary for display
            summary = self._create_research_summary(research_data)
            
            return {
                'success': True,
                'intent': 'research',
                'topic': topic,
                'summary': summary,
                'sources_count': research_data.get('sources_count', 0),
                'key_terms': research_data.get('key_terms', [])[:10],
                'definitions': research_data.get('definitions', [])[:2],
                'examples': research_data.get('examples', [])[:3],
                'sources': research_data.get('sources', []),
                'research_file': result.get('file_path'),
                'message': f"✅ Found information from {research_data.get('sources_count', 0)} sources",
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error in research request: {str(e)}")
            return {
                'success': False,
                'intent': 'research',
                'topic': topic,
                'error': str(e)
            }
    
    async def _handle_summary_request(self, topic: str, intent_result: Dict) -> Dict[str, Any]:
        """Handle summary requests"""
        
        try:
            self.logger.info(f"Creating summary for topic: {topic}")
            
            # Research first
            research_result = await self.research_agent.research_topic(topic)
            
            if not research_result['success']:
                return research_result
            
            # Create structured summary
            summary_result = await self.content_agent.create_summary(
                research_result['data'], topic
            )
            
            return {
                'success': True,
                'intent': 'summary',
                'topic': topic,
                'structured_summary': summary_result['summary'],
                'sources_count': research_result['data'].get('sources_count', 0),
                'message': f"✅ Summary created from {research_result['data'].get('sources_count', 0)} sources",
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error in summary request: {str(e)}")
            return {
                'success': False,
                'intent': 'summary',
                'topic': topic,
                'error': str(e)
            }
    
    async def _handle_comparison_request(self, topic: str, intent_result: Dict) -> Dict[str, Any]:
        """Handle comparison requests"""
        
        try:
            self.logger.info(f"Creating comparison for topic: {topic}")
            
            # Research first
            research_result = await self.research_agent.research_topic(topic)
            
            if not research_result['success']:
                return research_result
            
            # Extract comparison data
            comparison_result = await self.content_agent.create_comparison(
                research_result['data'], topic
            )
            
            return {
                'success': True,
                'intent': 'comparison',
                'topic': topic,
                'advantages': comparison_result['pros'],
                'disadvantages': comparison_result['cons'],
                'sources_count': research_result['data'].get('sources_count', 0),
                'message': f"✅ Comparison analysis completed from {research_result['data'].get('sources_count', 0)} sources",
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error in comparison request: {str(e)}")
            return {
                'success': False,
                'intent': 'comparison',
                'topic': topic,
                'error': str(e)
            }
    
    def _create_research_summary(self, research_data: Dict) -> str:
        """Create a concise text summary from research data"""
        
        summary_parts = []
        
        # Add definition
        definitions = research_data.get('definitions', [])
        if definitions:
            summary_parts.append(f"Definition: {definitions[0]}")
        
        # Add key points
        main_points = research_data.get('main_points', [])
        if main_points:
            summary_parts.append("\nKey Points:")
            for i, point in enumerate(main_points[:3], 1):
                title = point.get('title', f'Point {i}')
                summary_parts.append(f"{i}. {title}")
        
        # Add example
        examples = research_data.get('examples', [])
        if examples:
            summary_parts.append(f"\nExample: {examples[0]}")
        
        # Add conclusion
        conclusions = research_data.get('conclusion', [])
        if conclusions:
            summary_parts.append(f"\nKey Insight: {conclusions[0]}")
        
        return '\n'.join(summary_parts) if summary_parts else "No summary available."
    
    def _log_conversation(self, user_input: str, intent_result: Dict, result: Dict):
        """Log conversation for tracking"""
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'user_input': user_input,
            'intent': intent_result,
            'result_summary': {
                'success': result.get('success', False),
                'intent': result.get('intent'),
                'topic': result.get('topic'),
                'message': result.get('message', '')
            }
        }
        
        self.conversation_history.append(log_entry)
        
        # Save to file
        try:
            cache_dir = self.config.get('output.cache_directory', 'cache')
            log_file = os.path.join(cache_dir, f"conversation_{self.session_id}.json")
            
            with open(log_file, 'w', encoding='utf-8') as f:
                json.dump(self.conversation_history, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            self.logger.warning(f"Could not save conversation log: {e}")
    
    def get_conversation_history(self) -> List[Dict]:
        """Get conversation history"""
        return self.conversation_history
    
    def reset_session(self):
        """Reset current session"""
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.conversation_history = []
        self.logger.info(f"Session reset: {self.session_id}")

# CLI Interface
async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="AI Research & Presentation Agent")
    parser.add_argument('query', nargs='*', help='Query to process')
    parser.add_argument('--config', help='Config file path')
    parser.add_argument('--interactive', '-i', action='store_true', help='Interactive mode')
    parser.add_argument('--api', action='store_true', help='Start API server')
    
    args = parser.parse_args()
    
    # Initialize agent
    agent = MainAgent(args.config)
    
    if args.api:
        # Start API server (implement separately)
        print("API mode not implemented yet")
        return
    
    if args.interactive or not args.query:
        # Interactive mode
        print("🤖 AI Research & Presentation Agent")
        print("=" * 50)
        print("Commands: help, history, quit")
        print("Examples:")
        print("  'Create a presentation about AI'")
        print("  'Research machine learning'")
        print("  'Summarize blockchain'")
        print("=" * 50)
        
        while True:
            try:
                query = input("\n💬 You: ").strip()
                
                if not query:
                    continue
                
                if query.lower() in ['quit', 'exit', 'bye']:
                    print("👋 Goodbye!")
                    break
                
                if query.lower() == 'help':
                    print("\n📚 Available commands:")
                    print("  Create presentation: 'create slides about [topic]'")
                    print("  Research: 'research [topic]' or 'tell me about [topic]'")
                    print("  Summary: 'summarize [topic]'")
                    print("  Compare: 'pros and cons of [topic]'")
                    print("  History: 'history'")
                    print("  Quit: 'quit'")
                    continue
                
                if query.lower() == 'history':
                    history = agent.get_conversation_history()
                    print(f"\n📝 Conversation History ({len(history)} entries):")
                    for i, entry in enumerate(history[-5:], 1):  # Show last 5
                        intent = entry['intent']['intent']
                        topic = entry['intent']['topic']
                        success = "✅" if entry['result_summary']['success'] else "❌"
                        print(f"  {i}. {success} {intent.upper()}: {topic}")
                    continue
                
                print("\n🤖 Agent: Processing your request...")
                result = await agent.process_request(query)
                
                # Display result
                if result['success']:
                    print(f"✅ {result.get('message', 'Completed successfully')}")
                    
                    # Show additional info based on intent
                    intent = result.get('intent')
                    if intent == 'presentation':
                        print(f"📊 Slides: {result.get('slide_count', 0)}")
                        print(f"📚 Sources: {result.get('sources_count', 0)}")
                        print(f"💾 File: {result.get('presentation_file', 'N/A')}")
                    elif intent == 'research':
                        print(f"📚 Sources: {result.get('sources_count', 0)}")
                        if result.get('key_terms'):
                            print(f"🔑 Key terms: {', '.join(result['key_terms'][:5])}")
                else:
                    print(f"❌ Error: {result.get('error', 'Unknown error')}")
                
            except KeyboardInterrupt:
                print("\n👋 Goodbye!")
                break
            except Exception as e:
                print(f"❌ Error: {e}")
    
    else:
        # Single query mode
        query = ' '.join(args.query)
        result = await agent.process_request(query)
        print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main())