#!/usr/bin/env python3
"""
Test script for Claude API calls to diagnose hanging issues
"""

import os
import sys
import json
import time
import asyncio
import logging
from datetime import datetime
from dotenv import load_dotenv

# Try to import anthropic
try:
    from anthropic import Anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    print("❌ Anthropic package not available")

load_dotenv()

# Configuration
API_PROVIDER = os.getenv("API_PROVIDER", "claude").lower()
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY", "")
CLAUDE_BASE_URL = os.getenv("CLAUDE_BASE_URL", "https://api.anthropic.com")
MODEL_NAME = os.getenv("MODEL_NAME", "claude-3-5-sonnet-20241022")

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_environment():
    """Test environment configuration"""
    print("🔧 TESTING ENVIRONMENT CONFIGURATION")
    print("=" * 50)
    
    print(f"API Provider: {API_PROVIDER}")
    print(f"Claude API Key: {'Set' if CLAUDE_API_KEY else 'Not set'}")
    print(f"Claude Base URL: {CLAUDE_BASE_URL}")
    print(f"Model Name: {MODEL_NAME}")
    print(f"Anthropic Available: {ANTHROPIC_AVAILABLE}")
    
    if not ANTHROPIC_AVAILABLE:
        print("❌ Cannot proceed without anthropic package")
        return False
    
    if not CLAUDE_API_KEY:
        print("❌ Cannot proceed without CLAUDE_API_KEY")
        return False
    
    print("✅ Environment configuration looks good")
    return True

def test_sync_claude_simple():
    """Test simple synchronous Claude API call"""
    print("\n🧪 TESTING SIMPLE SYNCHRONOUS CLAUDE API CALL")
    print("=" * 50)
    
    try:
        # Initialize client
        print("Initializing Claude client...")
        client = Anthropic(api_key=CLAUDE_API_KEY)
        print("✅ Client initialized successfully")
        
        # Simple test message
        print("Making simple API call...")
        start_time = time.time()
        
        response = client.messages.create(
            model=MODEL_NAME,
            max_tokens=100,
            temperature=0.2,
            messages=[
                {"role": "user", "content": "Say 'Hello, this is a test!' in Hindi."}
            ]
        )
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"✅ API call completed in {duration:.2f} seconds")
        print(f"Response: {response.content[0].text}")
        
        return True
        
    except Exception as e:
        print(f"❌ Simple API call failed: {str(e)}")
        return False

def test_sync_claude_translation():
    """Test synchronous Claude API call with translation task"""
    print("\n🧪 TESTING SYNCHRONOUS CLAUDE TRANSLATION")
    print("=" * 50)
    
    try:
        client = Anthropic(api_key=CLAUDE_API_KEY)
        
        # Sample question data
        sample_records = [
            {
                "_id": "test123",
                "question": "What is the capital of India?",
                "options": ["(a) Mumbai", "(b) Delhi", "(c) Kolkata", "(d) Chennai"],
                "answer": "Answer: (b) Delhi",
                "explanation": "Delhi is the capital city of India.",
                "exam_category": "General Knowledge",
                "exam_sub_category": "Geography"
            }
        ]
        
        # Create translation prompt (simplified version)
        prompt = f"""
Translate this English question to Hindi. Return only a JSON array with the same structure:

Input: {json.dumps(sample_records, ensure_ascii=False)}

Translate the question, options, answer, and explanation to Hindi. Keep the same JSON structure.
"""
        
        print("Making translation API call...")
        start_time = time.time()
        
        response = client.messages.create(
            model=MODEL_NAME,
            max_tokens=1000,
            temperature=0.2,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"✅ Translation API call completed in {duration:.2f} seconds")
        print(f"Response length: {len(response.content[0].text)} characters")
        print(f"Response preview: {response.content[0].text[:200]}...")
        
        # Try to parse JSON
        try:
            content = response.content[0].text
            start_idx = content.find('[')
            end_idx = content.rfind(']') + 1
            
            if start_idx != -1 and end_idx != 0:
                json_str = content[start_idx:end_idx]
                parsed = json.loads(json_str)
                print(f"✅ JSON parsing successful: {len(parsed)} records")
            else:
                print("⚠️  No JSON array found in response")
        except Exception as e:
            print(f"⚠️  JSON parsing failed: {str(e)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Translation API call failed: {str(e)}")
        return False

async def test_async_claude_simple():
    """Test asynchronous Claude API call"""
    print("\n🧪 TESTING ASYNCHRONOUS CLAUDE API CALL")
    print("=" * 50)
    
    try:
        client = Anthropic(api_key=CLAUDE_API_KEY)
        
        # Run in executor to simulate async behavior
        loop = asyncio.get_event_loop()
        
        def claude_request():
            print("Making async API call...")
            start_time = time.time()
            
            response = client.messages.create(
                model=MODEL_NAME,
                max_tokens=100,
                temperature=0.2,
                messages=[
                    {"role": "user", "content": "Count from 1 to 5 in Hindi."}
                ]
            )
            
            end_time = time.time()
            duration = end_time - start_time
            print(f"Async API call completed in {duration:.2f} seconds")
            
            return response.content[0].text
        
        print("Starting async execution...")
        result = await loop.run_in_executor(None, claude_request)
        print(f"✅ Async result: {result}")
        
        return True
        
    except Exception as e:
        print(f"❌ Async API call failed: {str(e)}")
        return False

async def test_async_with_timeout():
    """Test async Claude API call with timeout"""
    print("\n🧪 TESTING ASYNC CLAUDE API CALL WITH TIMEOUT")
    print("=" * 50)
    
    try:
        client = Anthropic(api_key=CLAUDE_API_KEY)
        
        def claude_request():
            print("Making API call with timeout monitoring...")
            start_time = time.time()
            
            response = client.messages.create(
                model=MODEL_NAME,
                max_tokens=500,
                temperature=0.2,
                messages=[
                    {"role": "user", "content": "Translate 'Hello World' to Hindi and explain the translation."}
                ]
            )
            
            end_time = time.time()
            duration = end_time - start_time
            print(f"API call with timeout completed in {duration:.2f} seconds")
            
            return response.content[0].text
        
        # Set a timeout of 60 seconds
        print("Starting async execution with 60s timeout...")
        result = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(None, claude_request),
            timeout=60.0
        )
        
        print(f"✅ Timeout test result: {result[:100]}...")
        return True
        
    except asyncio.TimeoutError:
        print("❌ API call timed out after 60 seconds")
        return False
    except Exception as e:
        print(f"❌ Timeout test failed: {str(e)}")
        return False

def test_multiple_requests():
    """Test multiple sequential requests"""
    print("\n🧪 TESTING MULTIPLE SEQUENTIAL REQUESTS")
    print("=" * 50)
    
    try:
        client = Anthropic(api_key=CLAUDE_API_KEY)
        
        for i in range(3):
            print(f"Making request {i+1}/3...")
            start_time = time.time()
            
            response = client.messages.create(
                model=MODEL_NAME,
                max_tokens=50,
                temperature=0.2,
                messages=[
                    {"role": "user", "content": f"Say 'Request number {i+1}' in Hindi."}
                ]
            )
            
            end_time = time.time()
            duration = end_time - start_time
            
            print(f"✅ Request {i+1} completed in {duration:.2f}s: {response.content[0].text}")
            
            # Small delay between requests
            time.sleep(1)
        
        print("✅ All multiple requests completed successfully")
        return True
        
    except Exception as e:
        print(f"❌ Multiple requests failed: {str(e)}")
        return False

async def run_all_tests():
    """Run all tests"""
    print("🚀 CLAUDE API DIAGNOSTIC TESTS")
    print("=" * 60)
    print(f"Started at: {datetime.now()}")
    print()
    
    if not test_environment():
        return
    
    # Test results
    results = []
    
    # Test 1: Simple sync call
    results.append(("Simple Sync Call", test_sync_claude_simple()))
    
    # Test 2: Translation sync call
    results.append(("Translation Sync Call", test_sync_claude_translation()))
    
    # Test 3: Simple async call
    results.append(("Simple Async Call", await test_async_claude_simple()))
    
    # Test 4: Async with timeout
    results.append(("Async with Timeout", await test_async_with_timeout()))
    
    # Test 5: Multiple requests
    results.append(("Multiple Requests", test_multiple_requests()))
    
    # Summary
    print("\n📊 TEST RESULTS SUMMARY")
    print("=" * 60)
    
    passed = 0
    failed = 0
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name:<25} {status}")
        if result:
            passed += 1
        else:
            failed += 1
    
    print(f"\nTotal: {len(results)} tests")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    
    if failed > 0:
        print("\n🔍 TROUBLESHOOTING SUGGESTIONS:")
        print("1. Check your Claude API key is valid")
        print("2. Verify network connectivity to api.anthropic.com")
        print("3. Check if there are rate limits being hit")
        print("4. Try reducing batch size or adding delays")
        print("5. Check if the model name is correct")
    else:
        print("\n🎉 All tests passed! The Claude API is working correctly.")
        print("The hanging issue might be in the async/threading logic of the main service.")

def main():
    """Main function"""
    try:
        asyncio.run(run_all_tests())
    except KeyboardInterrupt:
        print("\n\n👋 Tests interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Unexpected error: {str(e)}")

if __name__ == "__main__":
    main()
