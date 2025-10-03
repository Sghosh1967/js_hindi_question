#!/usr/bin/env python3
"""
Debug script to identify the hanging issue in the main service
"""

import os
import sys
import json
import logging
import time
import asyncio
from datetime import datetime
from dotenv import load_dotenv
from anthropic import Anthropic
from pymongo import MongoClient
from bson.objectid import ObjectId

load_dotenv()

# Configuration
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "claude-3-5-sonnet-20241022")
MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "")

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class DebugHindiTranslator:
    """Simplified translator for debugging"""
    
    def __init__(self):
        self.claude_client = Anthropic(api_key=CLAUDE_API_KEY)
        self.model = MODEL_NAME
    
    def _create_hindi_batch_prompt(self, records: list) -> str:
        """Create batch translation prompt"""
        minimized = []
        for r in records:
            obj = {
                k: r.get(k) for k in [
                    "question", "options", "answer", "explanation",
                    "exam_category", "exam_sub_category"
                ] if k in r
            }
            if r.get("_id"):
                obj["_id"] = str(r["_id"]) 
            minimized.append(obj)

        input_array = json.dumps(minimized, ensure_ascii=False)
        
        prompt = f"""
Translate this English question data to Hindi. Return only a JSON array with the same structure:

{input_array}

Translate question, options, answer, explanation to Hindi. Keep same JSON structure.
"""
        return prompt
    
    def translate_sync(self, records: list) -> list:
        """Synchronous translation"""
        logger.info(f"Starting sync translation of {len(records)} records")
        
        prompt = self._create_hindi_batch_prompt(records)
        
        try:
            logger.info("Making Claude API request...")
            start_time = time.time()
            
            response = self.claude_client.messages.create(
                model=self.model,
                max_tokens=4000,
                temperature=0.2,
                messages=[{"role": "user", "content": prompt}]
            )
            
            end_time = time.time()
            logger.info(f"Claude API request completed in {end_time - start_time:.2f}s")
            
            # Extract JSON
            content = response.content[0].text
            logger.info(f"Response length: {len(content)} characters")
            
            start_idx = content.find('[')
            end_idx = content.rfind(']') + 1
            
            if start_idx != -1 and end_idx != 0:
                json_str = content[start_idx:end_idx]
                translated = json.loads(json_str)
                logger.info(f"Successfully parsed {len(translated)} translated records")
                return translated
            else:
                logger.error("No JSON array found in response")
                return []
                
        except Exception as e:
            logger.error(f"Translation error: {str(e)}")
            return []
    
    async def translate_async(self, records: list) -> list:
        """Asynchronous translation"""
        logger.info(f"Starting async translation of {len(records)} records")
        
        prompt = self._create_hindi_batch_prompt(records)
        
        try:
            logger.info("Making async Claude API request...")
            start_time = time.time()
            
            # Run in executor
            loop = asyncio.get_event_loop()
            
            def claude_request():
                logger.info("Inside executor: making Claude request")
                response = self.claude_client.messages.create(
                    model=self.model,
                    max_tokens=4000,
                    temperature=0.2,
                    messages=[{"role": "user", "content": prompt}]
                )
                logger.info("Inside executor: Claude request completed")
                return response.content[0].text
            
            logger.info("Submitting to executor...")
            content = await loop.run_in_executor(None, claude_request)
            
            end_time = time.time()
            logger.info(f"Async Claude API request completed in {end_time - start_time:.2f}s")
            
            # Extract JSON
            logger.info(f"Response length: {len(content)} characters")
            
            start_idx = content.find('[')
            end_idx = content.rfind(']') + 1
            
            if start_idx != -1 and end_idx != 0:
                json_str = content[start_idx:end_idx]
                translated = json.loads(json_str)
                logger.info(f"Successfully parsed {len(translated)} translated records")
                return translated
            else:
                logger.error("No JSON array found in response")
                return []
                
        except Exception as e:
            logger.error(f"Async translation error: {str(e)}")
            return []

class DebugDatabase:
    """Simplified database for debugging"""
    
    def __init__(self):
        self.client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        self.db = self.client[MONGODB_DATABASE]
    
    def get_sample_records(self, collection_name: str, limit: int = 2) -> list:
        """Get sample records for testing"""
        try:
            collection = self.db[collection_name]
            records = list(collection.find().limit(limit))
            logger.info(f"Retrieved {len(records)} sample records from {collection_name}")
            return records
        except Exception as e:
            logger.error(f"Error getting sample records: {str(e)}")
            return []
    
    def store_hindi_records(self, collection_name: str, records: list) -> int:
        """Store Hindi records"""
        try:
            hindi_collection_name = f"{collection_name}_hindi_debug"
            hindi_collection = self.db[hindi_collection_name]
            
            documents = []
            for record in records:
                doc = {
                    **record,
                    "language": "hindi",
                    "translated_at": datetime.now(),
                    "debug_test": True
                }
                documents.append(doc)
            
            result = hindi_collection.insert_many(documents)
            count = len(result.inserted_ids)
            logger.info(f"Stored {count} Hindi records in {hindi_collection_name}")
            return count
            
        except Exception as e:
            logger.error(f"Error storing Hindi records: {str(e)}")
            return 0

async def test_sync_flow():
    """Test synchronous flow"""
    logger.info("🧪 TESTING SYNCHRONOUS FLOW")
    logger.info("=" * 40)
    
    try:
        # Initialize components
        translator = DebugHindiTranslator()
        database = DebugDatabase()
        
        # Get sample data
        records = database.get_sample_records("delhi_police_constable_questions", 2)
        if not records:
            logger.error("No sample records found")
            return False
        
        # Translate
        hindi_records = translator.translate_sync(records)
        if not hindi_records:
            logger.error("Translation failed")
            return False
        
        # Store
        stored_count = database.store_hindi_records("delhi_police_constable_questions", hindi_records)
        
        logger.info(f"✅ Sync flow completed: {stored_count} records stored")
        return True
        
    except Exception as e:
        logger.error(f"❌ Sync flow failed: {str(e)}")
        return False

async def test_async_flow():
    """Test asynchronous flow"""
    logger.info("\n🧪 TESTING ASYNCHRONOUS FLOW")
    logger.info("=" * 40)
    
    try:
        # Initialize components
        translator = DebugHindiTranslator()
        database = DebugDatabase()
        
        # Get sample data
        records = database.get_sample_records("delhi_police_constable_questions", 2)
        if not records:
            logger.error("No sample records found")
            return False
        
        # Translate async
        logger.info("Starting async translation...")
        hindi_records = await translator.translate_async(records)
        logger.info("Async translation completed")
        
        if not hindi_records:
            logger.error("Async translation failed")
            return False
        
        # Store
        stored_count = database.store_hindi_records("delhi_police_constable_questions", hindi_records)
        
        logger.info(f"✅ Async flow completed: {stored_count} records stored")
        return True
        
    except Exception as e:
        logger.error(f"❌ Async flow failed: {str(e)}")
        return False

async def test_parallel_async():
    """Test parallel async operations"""
    logger.info("\n🧪 TESTING PARALLEL ASYNC OPERATIONS")
    logger.info("=" * 40)
    
    try:
        translator = DebugHindiTranslator()
        database = DebugDatabase()
        
        # Get sample data for multiple batches
        records1 = database.get_sample_records("delhi_police_constable_questions", 1)
        records2 = database.get_sample_records("ibps_clerk_questions", 1)
        
        if not records1 or not records2:
            logger.error("Insufficient sample records")
            return False
        
        # Run parallel translations
        logger.info("Starting parallel async translations...")
        
        tasks = [
            translator.translate_async(records1),
            translator.translate_async(records2)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("Parallel async translations completed")
        
        # Check results
        success_count = 0
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Task {i+1} failed: {str(result)}")
            elif isinstance(result, list) and len(result) > 0:
                logger.info(f"Task {i+1} succeeded: {len(result)} records")
                success_count += 1
            else:
                logger.error(f"Task {i+1} returned empty result")
        
        logger.info(f"✅ Parallel async completed: {success_count}/2 tasks succeeded")
        return success_count == 2
        
    except Exception as e:
        logger.error(f"❌ Parallel async failed: {str(e)}")
        return False

async def main():
    """Main debug function"""
    logger.info("🔍 DEBUGGING SERVICE HANGING ISSUE")
    logger.info("=" * 60)
    logger.info(f"Started at: {datetime.now()}")
    
    # Test results
    results = []
    
    # Test 1: Sync flow
    results.append(("Synchronous Flow", await test_sync_flow()))
    
    # Test 2: Async flow
    results.append(("Asynchronous Flow", await test_async_flow()))
    
    # Test 3: Parallel async
    results.append(("Parallel Async", await test_parallel_async()))
    
    # Summary
    logger.info("\n📊 DEBUG RESULTS SUMMARY")
    logger.info("=" * 60)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{test_name:<25} {status}")
    
    failed_tests = [name for name, result in results if not result]
    
    if failed_tests:
        logger.info(f"\n❌ Failed tests: {', '.join(failed_tests)}")
        logger.info("The hanging issue is likely in one of these areas.")
    else:
        logger.info("\n🎉 All debug tests passed!")
        logger.info("The issue might be in the main service's event loop or semaphore handling.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Debug interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Debug error: {str(e)}")
        import traceback
        traceback.print_exc()
