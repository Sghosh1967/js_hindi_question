#!/usr/bin/env python3
"""
Fix script for Anthropic client initialization issue
"""

import os
import sys
import subprocess
import logging

def check_anthropic_version():
    """Check current anthropic version"""
    try:
        import anthropic
        print(f"Current anthropic version: {anthropic.__version__}")
        return anthropic.__version__
    except ImportError:
        print("Anthropic package not installed")
        return None

def test_anthropic_client():
    """Test anthropic client initialization"""
    try:
        from anthropic import Anthropic
        
        # Test with minimal parameters
        print("Testing Anthropic client initialization...")
        
        # Test 1: Basic initialization (should work)
        try:
            client = Anthropic(api_key="test-key")
            print("✅ Basic Anthropic client initialization successful")
        except Exception as e:
            print(f"❌ Basic initialization failed: {str(e)}")
            return False
        
        # Test 2: With base_url (might fail on older versions)
        try:
            client = Anthropic(api_key="test-key", base_url="https://api.anthropic.com")
            print("✅ Anthropic client with base_url successful")
        except Exception as e:
            print(f"⚠️  Anthropic client with base_url failed: {str(e)}")
            print("This might be the source of the 'proxies' error")
        
        return True
        
    except ImportError as e:
        print(f"❌ Failed to import Anthropic: {str(e)}")
        return False

def fix_anthropic_version():
    """Fix anthropic version"""
    print("Fixing anthropic package version...")
    
    try:
        # Uninstall current version
        print("Uninstalling current anthropic version...")
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "anthropic", "-y"], 
                      capture_output=True, text=True)
        
        # Install specific working version
        print("Installing anthropic==0.40.0...")
        result = subprocess.run([sys.executable, "-m", "pip", "install", "anthropic==0.40.0"], 
                               capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Successfully installed anthropic==0.40.0")
            return True
        else:
            print(f"❌ Failed to install anthropic: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"❌ Error fixing anthropic version: {str(e)}")
        return False

def check_environment():
    """Check environment configuration"""
    print("\nChecking environment configuration...")
    
    from dotenv import load_dotenv
    load_dotenv()
    
    api_provider = os.getenv('API_PROVIDER', 'gpt-oss').lower()
    print(f"API Provider: {api_provider}")
    
    if api_provider == 'claude':
        claude_key = os.getenv('CLAUDE_API_KEY')
        claude_url = os.getenv('CLAUDE_BASE_URL', 'https://api.anthropic.com')
        model_name = os.getenv('MODEL_NAME')
        
        print(f"Claude API Key: {'Set' if claude_key else 'Not set'}")
        print(f"Claude Base URL: {claude_url}")
        print(f"Model Name: {model_name}")
        
        if not claude_key:
            print("⚠️  CLAUDE_API_KEY not set - this will cause errors")
            return False
        
        if not model_name:
            print("⚠️  MODEL_NAME not set - this will cause errors")
            return False
            
    return True

def test_full_initialization():
    """Test full initialization with actual environment"""
    print("\nTesting full initialization with environment...")
    
    try:
        from dotenv import load_dotenv
        load_dotenv()
        
        api_provider = os.getenv('API_PROVIDER', 'gpt-oss').lower()
        
        if api_provider == 'claude':
            from anthropic import Anthropic
            
            claude_key = os.getenv('CLAUDE_API_KEY')
            claude_url = os.getenv('CLAUDE_BASE_URL', 'https://api.anthropic.com')
            
            if not claude_key:
                print("❌ CLAUDE_API_KEY not set, cannot test")
                return False
            
            # Test initialization as done in the main code
            try:
                if claude_url and claude_url != "https://api.anthropic.com":
                    client = Anthropic(
                        api_key=claude_key,
                        base_url=claude_url
                    )
                else:
                    client = Anthropic(
                        api_key=claude_key
                    )
                print("✅ Full Claude client initialization successful")
                return True
                
            except Exception as e:
                print(f"❌ Full initialization failed: {str(e)}")
                return False
        else:
            print("Using GPT-OSS, no Claude initialization needed")
            return True
            
    except Exception as e:
        print(f"❌ Error in full initialization test: {str(e)}")
        return False

def main():
    """Main fix function"""
    print("🔧 ANTHROPIC CLIENT ISSUE FIXER")
    print("=" * 40)
    
    # Check current version
    current_version = check_anthropic_version()
    
    # Test current client
    if not test_anthropic_client():
        print("\n🔧 Attempting to fix anthropic package...")
        if fix_anthropic_version():
            print("\n🧪 Testing after fix...")
            test_anthropic_client()
    
    # Check environment
    if not check_environment():
        print("\n⚠️  Environment configuration issues detected")
        print("Please check your .env file settings")
    
    # Test full initialization
    test_full_initialization()
    
    print("\n" + "=" * 40)
    print("Fix process completed!")
    print("\nIf issues persist:")
    print("1. Check your .env file has correct API_PROVIDER setting")
    print("2. Ensure CLAUDE_API_KEY is set if using Claude")
    print("3. Try switching to GPT-OSS temporarily:")
    print("   API_PROVIDER=gpt-oss")

if __name__ == "__main__":
    main()
