#!/usr/bin/env python3
"""
Test script to debug the translation service with a small batch
"""

import os
import json
import logging
import asyncio
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import the translator
from parallel_hindi_translator import HindiTranslatorAsync, RateLimiter

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def test_translation_service():
    """Test the translation service with a small batch"""
    
    # Sample test records
    test_records = [
        {
            "_id": "test123",
            "question": "What is 2 + 2?",
            "options": ["3", "4", "5", "6"],
            "answer": "4",
            "explanation": "Simple addition: 2 + 2 = 4",
            "grade": "Basic",
            "exam_name": "Test",
            "exam_category": "Mathematics",
            "exam_sub_category": "Arithmetic"
        }
    ]
    
    logger.info(f"Testing translation service with {len(test_records)} records")
    
    # Create rate limiter and translator
    rate_limiter = RateLimiter(base_delay=1.0)
    
    try:
        async with HindiTranslatorAsync(rate_limiter) as translator:
            logger.info("Translator initialized successfully")
            
            # Translate records
            logger.info("Starting translation...")
            hindi_records = await translator.translate_records_to_hindi(test_records)
            
            logger.info(f"Translation completed. Received {len(hindi_records)} translated records")
            
            if hindi_records:
                logger.info("✅ Translation successful!")
                for i, record in enumerate(hindi_records):
                    logger.info(f"Record {i+1}: {json.dumps(record, ensure_ascii=False)}")
                return True
            else:
                logger.error("❌ No translated records received")
                return False
                
    except Exception as e:
        logger.error(f"❌ Translation failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_translation_service())
    if success:
        print("✅ Translation service test passed")
    else:
        print("❌ Translation service test failed")
