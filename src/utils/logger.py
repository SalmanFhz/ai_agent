"""
Logger utilities for AI Research Agent
Provides comprehensive logging functionality with multiple handlers and formatters
"""

import os
import sys
import logging
import logging.handlers
from typing import Dict, Optional, Any
from datetime import datetime
from pathlib import Path
import json

class ColoredFormatter(logging.Formatter):
    """Colored formatter for console output"""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[35m',   # Magenta
        'RESET': '\033[0m'        # Reset
    }
    
    def format(self, record):
        # Get the original formatted message
        original_format = super().format(record)
        
        # Add color for console output
        if hasattr(record, 'levelname'):
            color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
            reset = self.COLORS['RESET']
            
            # Color the level name
            original_format = original_format.replace(
                record.levelname,
                f"{color}{record.levelname}{reset}"
            )
        
        return original_format

class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging"""
    
    def format(self, record):
        log_entry = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname',
                          'filename', 'module', 'lineno', 'funcName', 'created',
                          'msecs', 'relativeCreated', 'thread', 'threadName',
                          'processName', 'process', 'exc_info', 'exc_text', 'stack_info']:
                log_entry[key] = value
        
        return json.dumps(log_entry)

class AgentLogger:
    """Advanced logger for AI Research Agent"""
    
    def __init__(self, 
                 name: str = "ai_research_agent",
                 log_level: str = "INFO",
                 log_file: Optional[str] = None,
                 log_dir: str = "logs",
                 max_file_size: int = 10 * 1024 * 1024,  # 10MB
                 backup_count: int = 5,
                 enable_console: bool = True,
                 enable_json_logging: bool = False):
        
        self.name = name
        self.log_level = getattr(logging, log_level.upper())
        self.log_dir = Path(log_dir)
        self.log_file = log_file or f"{name}.log"
        self.max_file_size = max_file_size
        self.backup_count = backup_count
        self.enable_console = enable_console
        self.enable_json_logging = enable_json_logging
        
        # Create log directory
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize logger
        self.logger = logging.getLogger(name)
        self.logger.setLevel(self.log_level)
        
        # Clear existing handlers
        self.logger.handlers.clear()
        
        # Setup handlers
        self._setup_file_handler()
        if self.enable_console:
            self._setup_console_handler()
        if self.enable_json_logging:
            self._setup_json_handler()
    
    def _setup_file_handler(self):
        """Setup rotating file handler"""
        log_path = self.log_dir / self.log_file
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=self.max_file_size,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        
        file_formatter = logging.Formatter(
            fmt='%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(funcName)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        file_handler.setFormatter(file_formatter)
        file_handler.setLevel(self.log_level)
        self.logger.addHandler(file_handler)
    
    def _setup_console_handler(self):
        """Setup colored console handler"""
        console_handler = logging.StreamHandler(sys.stdout)
        
        console_formatter = ColoredFormatter(
            fmt='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        
        console_handler.setFormatter(console_formatter)
        console_handler.setLevel(self.log_level)
        self.logger.addHandler(console_handler)
    
    def _setup_json_handler(self):
        """Setup JSON structured logging handler"""
        json_path = self.log_dir / f"{self.name}_structured.log"
        
        json_handler = logging.handlers.RotatingFileHandler(
            json_path,
            maxBytes=self.max_file_size,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        
        json_formatter = JSONFormatter()
        json_handler.setFormatter(json_formatter)
        json_handler.setLevel(self.log_level)
        self.logger.addHandler(json_handler)
    
    def get_logger(self) -> logging.Logger:
        """Get the configured logger instance"""
        return self.logger
    
    def set_level(self, level: str):
        """Set logging level"""
        log_level = getattr(logging, level.upper())
        self.logger.setLevel(log_level)
        
        # Update all handlers
        for handler in self.logger.handlers:
            handler.setLevel(log_level)
    
    def add_file_handler(self, filename: str, level: str = "INFO"):
        """Add additional file handler"""
        log_path = self.log_dir / filename
        
        handler = logging.FileHandler(log_path, encoding='utf-8')
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s'
        )
        
        handler.setFormatter(formatter)
        handler.setLevel(getattr(logging, level.upper()))
        self.logger.addHandler(handler)
    
    def log_research_session(self, session_data: Dict[str, Any]):
        """Log research session data"""
        self.logger.info("Research session started", extra={
            'session_type': 'research',
            'query': session_data.get('query', ''),
            'max_articles': session_data.get('max_articles', 0),
            'search_engines': session_data.get('search_engines', [])
        })
    
    def log_content_extraction(self, url: str, success: bool, word_count: int = 0):
        """Log content extraction attempt"""
        if success:
            self.logger.info(f"Content extracted successfully from {url}", extra={
                'action': 'content_extraction',
                'url': url,
                'word_count': word_count,
                'success': True
            })
        else:
            self.logger.warning(f"Content extraction failed for {url}", extra={
                'action': 'content_extraction',
                'url': url,
                'success': False
            })
    
    def log_presentation_creation(self, topic: str, slide_count: int, filepath: str):
        """Log presentation creation"""
        self.logger.info(f"Presentation created: {topic}", extra={
            'action': 'presentation_creation',
            'topic': topic,
            'slide_count': slide_count,
            'filepath': filepath
        })
    
    def log_search_results(self, query: str, result_count: int, engine: str):
        """Log search results"""
        self.logger.info(f"Search completed: {query}", extra={
            'action': 'search',
            'query': query,
            'result_count': result_count,
            'search_engine': engine
        })
    
    def log_error_with_context(self, error: Exception, context: Dict[str, Any]):
        """Log error with additional context"""
        self.logger.error(f"Error occurred: {str(error)}", extra={
            'error_type': type(error).__name__,
            'error_message': str(error),
            'context': context
        }, exc_info=True)
    
    def log_performance_metric(self, metric_name: str, value: float, unit: str = ""):
        """Log performance metric"""
        self.logger.info(f"Performance metric: {metric_name}", extra={
            'metric_type': 'performance',
            'metric_name': metric_name,
            'value': value,
            'unit': unit
        })
    
    def get_log_stats(self) -> Dict[str, Any]:
        """Get logging statistics"""
        stats = {
            'logger_name': self.name,
            'log_level': logging.getLevelName(self.log_level),
            'handler_count': len(self.logger.handlers),
            'log_directory': str(self.log_dir),
            'log_file': self.log_file
        }
        
        # Get log file sizes
        log_files = {}
        for handler in self.logger.handlers:
            if hasattr(handler, 'baseFilename'):
                try:
                    filepath = Path(handler.baseFilename)
                    if filepath.exists():
                        log_files[filepath.name] = filepath.stat().st_size
                except:
                    pass
        
        stats['log_files'] = log_files
        return stats

class ContextLogger:
    """Context manager for logging operations with timing"""
    
    def __init__(self, logger: logging.Logger, operation: str, level: int = logging.INFO):
        self.logger = logger
        self.operation = operation
        self.level = level
        self.start_time = None
    
    def __enter__(self):
        self.start_time = datetime.now()
        self.logger.log(self.level, f"Starting {self.operation}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        duration = datetime.now() - self.start_time
        
        if exc_type is None:
            self.logger.log(self.level, f"Completed {self.operation} in {duration.total_seconds():.2f}s")
        else:
            self.logger.error(f"Failed {self.operation} after {duration.total_seconds():.2f}s: {exc_val}")

def setup_logging(config: Dict[str, Any]) -> AgentLogger:
    """Setup logging from configuration"""
    logging_config = config.get('logging', {})
    
    agent_logger = AgentLogger(
        name=config.get('name', 'ai_research_agent'),
        log_level=logging_config.get('level', 'INFO'),
        log_file=logging_config.get('file', 'agent.log'),
        log_dir=logging_config.get('directory', 'logs'),
        max_file_size=logging_config.get('max_file_size', 10 * 1024 * 1024),
        backup_count=logging_config.get('backup_count', 5),
        enable_console=logging_config.get('enable_console', True),
        enable_json_logging=logging_config.get('enable_json', False)
    )
    
    return agent_logger

def get_logger(name: str = None) -> logging.Logger:
    """Get logger instance"""
    if name is None:
        name = "ai_research_agent"
    return logging.getLogger(name)

# Global logger instance
_global_logger = None

def setup_global_logger(config: Dict[str, Any] = None) -> AgentLogger:
    """Setup global logger instance"""
    global _global_logger
    
    if config is None:
        config = {
            'logging': {
                'level': 'INFO',
                'file': 'agent.log',
                'directory': 'logs'
            }
        }
    
    _global_logger = setup_logging(config)
    return _global_logger

def get_global_logger() -> logging.Logger:
    """Get global logger instance"""
    global _global_logger
    
    if _global_logger is None:
        _global_logger = setup_global_logger()
    
    return _global_logger.get_logger()

# Convenience logging functions
def log_info(message: str, **kwargs):
    """Log info message"""
    get_global_logger().info(message, extra=kwargs)

def log_warning(message: str, **kwargs):
    """Log warning message"""
    get_global_logger().warning(message, extra=kwargs)

def log_error(message: str, **kwargs):
    """Log error message"""
    get_global_logger().error(message, extra=kwargs)

def log_debug(message: str, **kwargs):
    """Log debug message"""
    get_global_logger().debug(message, extra=kwargs)

def log_with_context(operation: str, level: int = logging.INFO):
    """Context manager for logging operations"""
    return ContextLogger(get_global_logger(), operation, level)

if __name__ == "__main__":
    # Test the logger
    import tempfile
    import shutil
    
    # Create temporary directory for logs
    temp_dir = tempfile.mkdtemp()
    
    try:
        print("Testing AI Research Agent Logger")
        print("=" * 50)
        
        # Test basic logging
        config = {
            'logging': {
                'level': 'DEBUG',
                'file': 'test_agent.log',
                'directory': temp_dir,
                'enable_console': True,
                'enable_json': True
            }
        }
        
        logger_manager = setup_logging(config)
        logger = logger_manager.get_logger()
        
        # Test different log levels
        logger.debug("This is a debug message")
        logger.info("This is an info message")
        logger.warning("This is a warning message")
        logger.error("This is an error message")
        
        # Test structured logging
        logger_manager.log_research_session({
            'query': 'artificial intelligence',
            'max_articles': 10,
            'search_engines': ['duckduckgo']
        })
        
        logger_manager.log_content_extraction(
            'https://example.com',
            success=True,
            word_count=1500
        )
        
        logger_manager.log_presentation_creation(
            'AI Research',
            slide_count=12,
            filepath='/tmp/presentation.pptx'
        )
        
        # Test context logging
        with ContextLogger(logger, "test operation"):
            import time
            time.sleep(0.1)
        
        # Test error logging
        try:
            raise ValueError("Test error")
        except ValueError as e:
            logger_manager.log_error_with_context(e, {'test_context': 'value'})
        
        # Test performance logging
        logger_manager.log_performance_metric('processing_time', 2.5, 'seconds')
        
        # Get statistics
        stats = logger_manager.get_log_stats()
        print(f"Logger stats: {stats}")
        
        print("✓ All logging tests passed!")
        
    except Exception as e:
        print(f"✗ Test failed: {str(e)}")
        
    finally:
        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)