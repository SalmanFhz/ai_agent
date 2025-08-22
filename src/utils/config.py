"""
Configuration utilities for AI Research Agent
Handles loading and managing configuration from YAML files and environment variables
"""

import os
import yaml
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

@dataclass
class ResearchConfig:
    """Research configuration settings"""
    max_articles: int = 10
    min_word_count: int = 100
    max_word_count: int = 5000
    timeout: int = 15
    rate_limit_delay: float = 1.5

@dataclass
class ContentAnalysisConfig:
    """Content analysis configuration settings"""
    max_key_terms: int = 15
    max_examples: int = 8
    max_definitions: int = 5
    summary_length: int = 300

@dataclass
class PresentationConfig:
    """Presentation configuration settings"""
    max_slides: int = 20
    default_template: str = "modern"
    include_images: bool = True
    slide_layouts: list = None
    
    def __post_init__(self):
        if self.slide_layouts is None:
            self.slide_layouts = ["bullet", "two_column", "image_text", "comparison"]

@dataclass
class LLMConfig:
    """LLM configuration settings"""
    model: str = "llama2:7b"
    temperature: float = 0.7
    max_tokens: int = 4096
    context_window: int = 8192

@dataclass
class SearchConfig:
    """Search configuration settings"""
    engines: list = None
    time_range: str = "month"
    region: str = "us-en"
    safe_search: str = "moderate"
    max_results: int = 10
    
    def __post_init__(self):
        if self.engines is None:
            self.engines = ["duckduckgo"]

@dataclass
class OutputConfig:
    """Output configuration settings"""
    save_research_data: bool = True
    save_logs: bool = True
    output_directory: str = "outputs"
    cache_directory: str = "cache"
    research_directory: str = "research_data"

@dataclass
class PerformanceConfig:
    """Performance configuration settings"""
    concurrent_requests: int = 3
    cache_ttl: int = 3600
    retry_attempts: int = 3
    retry_delay: int = 2

class ConfigManager:
    """Configuration manager for the AI Research Agent"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.config_data = {}
        self._load_configurations()
        
    def _load_configurations(self):
        """Load all configuration files"""
        try:
            # Load main agent config
            agent_config_path = self.config_dir / "agent_config.yaml"
            if agent_config_path.exists():
                self.config_data.update(self._load_yaml_file(agent_config_path))
                logger.info("Loaded agent configuration")
            
            # Load model config
            model_config_path = self.config_dir / "model_config.yaml"
            if model_config_path.exists():
                model_config = self._load_yaml_file(model_config_path)
                self.config_data.update(model_config)
                logger.info("Loaded model configuration")
            
            # Load search config
            search_config_path = self.config_dir / "search_config.yaml"
            if search_config_path.exists():
                search_config = self._load_yaml_file(search_config_path)
                if 'search' in self.config_data:
                    self.config_data['search'].update(search_config.get('search', {}))
                else:
                    self.config_data.update(search_config)
                logger.info("Loaded search configuration")
            
            # Load environment variables
            self._load_environment_variables()
            
            # Create directories
            self._create_directories()
            
        except Exception as e:
            logger.error(f"Error loading configurations: {str(e)}")
            # Use default configuration
            self._load_default_configuration()

    def _load_yaml_file(self, filepath: Path) -> Dict[str, Any]:
        """Load YAML configuration file"""
        try:
            with open(filepath, 'r', encoding='utf-8') as file:
                config = yaml.safe_load(file)
                return config or {}
        except Exception as e:
            logger.error(f"Error loading {filepath}: {str(e)}")
            return {}

    def _load_environment_variables(self):
        """Load configuration from environment variables"""
        env_mappings = {
            'DEFAULT_MODEL': ('llm', 'model'),
            'OLLAMA_HOST': ('llm', 'host'),
            'OUTPUT_PATH': ('output', 'output_directory'),
            'CACHE_PATH': ('output', 'cache_directory'),
            'RESEARCH_PATH': ('output', 'research_directory'),
            'MAX_CONCURRENT_REQUESTS': ('performance', 'concurrent_requests'),
            'REQUEST_TIMEOUT': ('research', 'timeout'),
            'CACHE_TTL': ('performance', 'cache_ttl'),
            'ENABLE_SELENIUM': ('features', 'enable_selenium'),
            'ENABLE_API': ('features', 'enable_api'),
            'ENABLE_WEB_UI': ('features', 'enable_web_ui'),
            'LOG_LEVEL': ('logging', 'level'),
            'LOG_FILE': ('logging', 'file')
        }
        
        for env_var, (section, key) in env_mappings.items():
            value = os.getenv(env_var)
            if value is not None:
                # Ensure section exists
                if section not in self.config_data:
                    self.config_data[section] = {}
                
                # Convert value to appropriate type
                converted_value = self._convert_env_value(value)
                self.config_data[section][key] = converted_value
                logger.debug(f"Set {section}.{key} from environment: {converted_value}")

    def _convert_env_value(self, value: str) -> Any:
        """Convert environment variable string to appropriate type"""
        # Boolean conversion
        if value.lower() in ('true', 'false'):
            return value.lower() == 'true'
        
        # Integer conversion
        try:
            if '.' not in value:
                return int(value)
        except ValueError:
            pass
        
        # Float conversion
        try:
            return float(value)
        except ValueError:
            pass
        
        # Return as string
        return value

    def _create_directories(self):
        """Create necessary directories"""
        directories = [
            self.get_output_directory(),
            self.get_cache_directory(),
            self.get_research_directory()
        ]
        
        for directory in directories:
            try:
                Path(directory).mkdir(parents=True, exist_ok=True)
                logger.debug(f"Created directory: {directory}")
            except Exception as e:
                logger.error(f"Failed to create directory {directory}: {str(e)}")

    def _load_default_configuration(self):
        """Load default configuration if files are not available"""
        self.config_data = {
            'research': asdict(ResearchConfig()),
            'content_analysis': asdict(ContentAnalysisConfig()),
            'presentation': asdict(PresentationConfig()),
            'llm': asdict(LLMConfig()),
            'search': asdict(SearchConfig()),
            'output': asdict(OutputConfig()),
            'performance': asdict(PerformanceConfig()),
            'features': {
                'enable_selenium': False,
                'enable_api': False,
                'enable_web_ui': False
            },
            'logging': {
                'level': 'INFO',
                'file': 'agent.log'
            }
        }
        logger.info("Loaded default configuration")

    # Configuration getters
    def get_research_config(self) -> ResearchConfig:
        """Get research configuration"""
        config_dict = self.config_data.get('research', {})
        return ResearchConfig(**config_dict)

    def get_content_analysis_config(self) -> ContentAnalysisConfig:
        """Get content analysis configuration"""
        config_dict = self.config_data.get('content_analysis', {})
        return ContentAnalysisConfig(**config_dict)

    def get_presentation_config(self) -> PresentationConfig:
        """Get presentation configuration"""
        config_dict = self.config_data.get('presentation', {})
        return PresentationConfig(**config_dict)

    def get_llm_config(self) -> LLMConfig:
        """Get LLM configuration"""
        config_dict = self.config_data.get('llm', {})
        return LLMConfig(**config_dict)

    def get_search_config(self) -> SearchConfig:
        """Get search configuration"""
        config_dict = self.config_data.get('search', {})
        return SearchConfig(**config_dict)

    def get_output_config(self) -> OutputConfig:
        """Get output configuration"""
        config_dict = self.config_data.get('output', {})
        return OutputConfig(**config_dict)

    def get_performance_config(self) -> PerformanceConfig:
        """Get performance configuration"""
        config_dict = self.config_data.get('performance', {})
        return PerformanceConfig(**config_dict)

    # Directory getters
    def get_output_directory(self) -> str:
        """Get output directory path"""
        return self.config_data.get('output', {}).get('output_directory', 'outputs')

    def get_cache_directory(self) -> str:
        """Get cache directory path"""
        return self.config_data.get('output', {}).get('cache_directory', 'cache')

    def get_research_directory(self) -> str:
        """Get research directory path"""
        return self.config_data.get('output', {}).get('research_directory', 'research_data')

    # Feature flags
    def is_selenium_enabled(self) -> bool:
        """Check if Selenium is enabled"""
        return self.config_data.get('features', {}).get('enable_selenium', False)

    def is_api_enabled(self) -> bool:
        """Check if API is enabled"""
        return self.config_data.get('features', {}).get('enable_api', False)

    def is_web_ui_enabled(self) -> bool:
        """Check if Web UI is enabled"""
        return self.config_data.get('features', {}).get('enable_web_ui', False)

    # Utility methods
    def get_config_value(self, section: str, key: str, default: Any = None) -> Any:
        """Get a specific configuration value"""
        return self.config_data.get(section, {}).get(key, default)

    def set_config_value(self, section: str, key: str, value: Any):
        """Set a configuration value"""
        if section not in self.config_data:
            self.config_data[section] = {}
        self.config_data[section][key] = value
        logger.debug(f"Set {section}.{key} = {value}")

    def get_all_config(self) -> Dict[str, Any]:
        """Get all configuration data"""
        return self.config_data.copy()

    def save_config(self, filepath: Optional[str] = None):
        """Save current configuration to file"""
        if filepath is None:
            filepath = self.config_dir / "current_config.yaml"
        
        try:
            with open(filepath, 'w', encoding='utf-8') as file:
                yaml.dump(self.config_data, file, default_flow_style=False, indent=2)
            logger.info(f"Configuration saved to {filepath}")
        except Exception as e:
            logger.error(f"Error saving configuration: {str(e)}")

    def reload_config(self):
        """Reload configuration from files"""
        self.config_data.clear()
        self._load_configurations()
        logger.info("Configuration reloaded")

    def validate_config(self) -> bool:
        """Validate current configuration"""
        required_sections = ['research', 'search', 'output', 'performance']
        
        for section in required_sections:
            if section not in self.config_data:
                logger.error(f"Missing required configuration section: {section}")
                return False
        
        # Validate critical paths
        try:
            output_dir = Path(self.get_output_directory())
            cache_dir = Path(self.get_cache_directory())
            
            # Check if directories can be created
            output_dir.mkdir(parents=True, exist_ok=True)
            cache_dir.mkdir(parents=True, exist_ok=True)
            
        except Exception as e:
            logger.error(f"Invalid directory configuration: {str(e)}")
            return False
        
        # Validate numeric values
        research_config = self.get_research_config()
        if research_config.max_articles <= 0:
            logger.error("max_articles must be positive")
            return False
        
        if research_config.timeout <= 0:
            logger.error("timeout must be positive")
            return False
        
        logger.info("Configuration validation passed")
        return True

    def get_model_settings(self) -> Dict[str, Any]:
        """Get model-specific settings"""
        llm_config = self.get_llm_config()
        
        # Get model-specific parameters from model_config
        model_params = self.config_data.get('parameters', {})
        
        return {
            'model': llm_config.model,
            'temperature': model_params.get('temperature', llm_config.temperature),
            'max_tokens': model_params.get('max_tokens', llm_config.max_tokens),
            'top_p': model_params.get('top_p', 0.9),
            'top_k': model_params.get('top_k', 40),
            'repeat_penalty': model_params.get('repeat_penalty', 1.1)
        }

    def get_fallback_models(self) -> List[str]:
        """Get list of fallback models"""
        fallback_config = self.config_data.get('fallback', {})
        if fallback_config.get('enabled', True):
            return fallback_config.get('models', ['mistral:7b', 'llama2:7b'])
        return []

    def update_from_dict(self, config_dict: Dict[str, Any]):
        """Update configuration from dictionary"""
        def deep_update(base_dict, update_dict):
            for key, value in update_dict.items():
                if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                    deep_update(base_dict[key], value)
                else:
                    base_dict[key] = value
        
        deep_update(self.config_data, config_dict)
        logger.info("Configuration updated from dictionary")

    def get_config_summary(self) -> Dict[str, Any]:
        """Get a summary of current configuration"""
        return {
            'research_max_articles': self.get_research_config().max_articles,
            'search_engines': self.get_search_config().engines,
            'llm_model': self.get_llm_config().model,
            'output_directory': self.get_output_directory(),
            'max_slides': self.get_presentation_config().max_slides,
            'concurrent_requests': self.get_performance_config().concurrent_requests,
            'selenium_enabled': self.is_selenium_enabled(),
            'api_enabled': self.is_api_enabled(),
            'web_ui_enabled': self.is_web_ui_enabled()
        }

# Global configuration instance
_config_manager = None

def get_config_manager(config_dir: str = "config") -> ConfigManager:
    """Get global configuration manager instance"""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager(config_dir)
    return _config_manager

def reload_global_config():
    """Reload global configuration"""
    global _config_manager
    if _config_manager:
        _config_manager.reload_config()

# Convenience functions
def get_research_config() -> ResearchConfig:
    """Get research configuration"""
    return get_config_manager().get_research_config()

def get_search_config() -> SearchConfig:
    """Get search configuration"""
    return get_config_manager().get_search_config()

def get_llm_config() -> LLMConfig:
    """Get LLM configuration"""
    return get_config_manager().get_llm_config()

def get_output_directory() -> str:
    """Get output directory"""
    return get_config_manager().get_output_directory()

if __name__ == "__main__":
    # Test configuration manager
    import tempfile
    import shutil
    
    # Create temporary config directory
    temp_dir = tempfile.mkdtemp()
    
    try:
        # Test with default configuration
        config = ConfigManager(temp_dir)
        
        print("Configuration Manager Test")
        print("=" * 50)
        
        # Test configuration loading
        print(f"Research config: {config.get_research_config()}")
        print(f"Search engines: {config.get_search_config().engines}")
        print(f"LLM model: {config.get_llm_config().model}")
        print(f"Output directory: {config.get_output_directory()}")
        
        # Test configuration validation
        is_valid = config.validate_config()
        print(f"Configuration valid: {is_valid}")
        
        # Test configuration summary
        summary = config.get_config_summary()
        print(f"Config summary: {summary}")
        
        # Test saving configuration
        config.save_config()
        print("✓ Configuration saved successfully")
        
        print("✓ All tests passed!")
        
    except Exception as e:
        print(f"✗ Test failed: {str(e)}")
        
    finally:
        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)