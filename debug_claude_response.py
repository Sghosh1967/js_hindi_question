#!/usr/bin/env python3
"""
Debug script to test Claude API response handling
"""

import os
import json
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

try:
    from anthropic import Anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    logger.error("Anthropic package not installed")
    exit(1)

def test_claude_response():
    """Test Claude API response structure"""
    
    # Get configuration
    api_key = os.getenv("CLAUDE_API_KEY")
    base_url = os.getenv("CLAUDE_BASE_URL", "https://api.anthropic.com")
    model = os.getenv("MODEL_NAME", "claude-3-5-sonnet-20241022")
    
    if not api_key:
        logger.error("CLAUDE_API_KEY not found in environment")
        return False
    
    logger.info(f"Testing Claude API with model: {model}")
    logger.info(f"Base URL: {base_url}")
    
    # Initialize client
    try:
        if base_url and base_url != "https://api.anthropic.com":
            client = Anthropic(api_key=api_key, base_url=base_url)
        else:
            client = Anthropic(api_key=api_key)
        logger.info("Claude client initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Claude client: {e}")
        return False
    
    # Simple test prompt
    test_prompt = """
Translate this simple English question to Hindi and return as JSON array:

INPUT:
[{"question": "What is 2 + 2?", "options": ["3", "4", "5", "6"], "answer": "4"}]

OUTPUT FORMAT: Return only the JSON array with Hindi translation.
"""
    
    try:
        logger.info("Making Claude API request...")
        
        response = client.messages.create(
            model=model,
            max_tokens=1000,
            temperature=0.2,
            messages=[{"role": "user", "content": test_prompt}]
        )
        
        logger.info("Claude API request completed")
        
        # Debug response structure
        logger.info(f"Response type: {type(response)}")
        logger.info(f"Response attributes: {dir(response)}")
        
        if hasattr(response, 'content'):
            logger.info(f"Content type: {type(response.content)}")
            logger.info(f"Content length: {len(response.content)}")
            
            if response.content and len(response.content) > 0:
                first_content = response.content[0]
                logger.info(f"First content type: {type(first_content)}")
                logger.info(f"First content attributes: {dir(first_content)}")
                
                if hasattr(first_content, 'text'):
                    text_content = first_content.text
                    logger.info(f"Text content length: {len(text_content)}")
                    logger.info(f"Text content: {text_content}")
                    
                    # Try to parse JSON
                    try:
                        start_idx = text_content.find('[')
                        end_idx = text_content.rfind(']') + 1
                        
                        if start_idx != -1 and end_idx != 0:
                            json_str = text_content[start_idx:end_idx]
                            parsed = json.loads(json_str)
                            logger.info(f"✅ JSON parsing successful: {len(parsed)} records")
                            logger.info(f"Parsed content: {parsed}")
                            return True
                        else:
                            logger.error("❌ No JSON array found in response")
                            return False
                    except json.JSONDecodeError as e:
                        logger.error(f"❌ JSON parsing failed: {e}")
                        return False
                else:
                    logger.error("❌ No 'text' attribute in first content")
                    return False
            else:
                logger.error("❌ Response content is empty")
                return False
        else:
            logger.error("❌ No 'content' attribute in response")
            return False
            
    except Exception as e:
        logger.error(f"❌ Claude API request failed: {e}")
        return False

if __name__ == "__main__":
    success = test_claude_response()
    if success:
        print("✅ Claude API response test passed")
    else:
        print("❌ Claude API response test failed")
