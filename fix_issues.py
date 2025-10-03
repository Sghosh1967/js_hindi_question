#!/usr/bin/env python3
"""
Quick fix script for common issues in Hindi Translation Service
"""

import os
import sys
import subprocess
from pathlib import Path

def install_missing_dependencies():
    """Install any missing dependencies"""
    print("🔧 Installing missing dependencies...")
    
    try:
        # Install requirements
        result = subprocess.run([
            sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Dependencies installed successfully")
        else:
            print(f"❌ Error installing dependencies: {result.stderr}")
            
    except Exception as e:
        print(f"❌ Error running pip install: {str(e)}")

def fix_permissions():
    """Fix file permissions for executable scripts"""
    print("🔧 Fixing file permissions...")
    
    executable_files = [
        "run_translation.sh",
        "monitoring_dashboard.py", 
        "validate_setup.py",
        "fix_issues.py"
    ]
    
    for file in executable_files:
        if Path(file).exists():
            try:
                os.chmod(file, 0o755)
                print(f"✅ Made {file} executable")
            except Exception as e:
                print(f"❌ Error making {file} executable: {str(e)}")

def create_env_file():
    """Create .env file from example if it doesn't exist"""
    print("🔧 Checking environment configuration...")
    
    if not Path(".env").exists():
        if Path("config.env.example").exists():
            try:
                import shutil
                shutil.copy("config.env.example", ".env")
                print("✅ Created .env file from example")
                print("⚠️  Please edit .env file with your actual configuration")
            except Exception as e:
                print(f"❌ Error creating .env file: {str(e)}")
        else:
            print("❌ config.env.example not found")
    else:
        print("✅ .env file already exists")

def create_directories():
    """Create required directories"""
    print("🔧 Creating required directories...")
    
    directories = ["logs", "output", "config"]
    
    for dir_name in directories:
        try:
            Path(dir_name).mkdir(exist_ok=True)
            print(f"✅ Directory {dir_name}/ ready")
        except Exception as e:
            print(f"❌ Error creating {dir_name}/: {str(e)}")

def check_python_version():
    """Check Python version compatibility"""
    print("🔧 Checking Python version...")
    
    version = sys.version_info
    if version.major == 3 and version.minor >= 11:
        print(f"✅ Python {version.major}.{version.minor}.{version.micro} is compatible")
        return True
    else:
        print(f"❌ Python {version.major}.{version.minor}.{version.micro} is not compatible (requires 3.11+)")
        return False

def test_imports():
    """Test if all required imports work"""
    print("🔧 Testing imports...")
    
    required_modules = [
        ("requests", "requests"),
        ("pymongo", "pymongo"),
        ("bson.objectid", "ObjectId"),
        ("dotenv", "python-dotenv"),
        ("aiohttp", "aiohttp"),
        ("tenacity", "tenacity"),
        ("pydantic", "pydantic"),
        ("fastapi", "fastapi"),
        ("uvicorn", "uvicorn"),
        ("psutil", "psutil")
    ]
    
    failed_imports = []
    
    for module_name, package_name in required_modules:
        try:
            __import__(module_name)
            print(f"✅ {package_name}")
        except ImportError as e:
            print(f"❌ {package_name}: {str(e)}")
            failed_imports.append(package_name)
    
    return len(failed_imports) == 0

def main():
    """Main fix function"""
    print("🛠️  HINDI TRANSLATION SERVICE - ISSUE FIXER")
    print("=" * 50)
    
    # Check Python version first
    if not check_python_version():
        print("\n❌ Python version incompatible. Please upgrade to Python 3.11+")
        return False
    
    # Create directories
    create_directories()
    
    # Fix permissions
    fix_permissions()
    
    # Create env file
    create_env_file()
    
    # Install dependencies
    install_missing_dependencies()
    
    # Test imports
    print("\n🧪 Testing imports after fixes...")
    if test_imports():
        print("\n🎉 All imports successful!")
    else:
        print("\n⚠️  Some imports still failing. You may need to:")
        print("   1. Install missing packages manually")
        print("   2. Check your Python environment")
        print("   3. Use a virtual environment")
    
    print("\n✅ Fix process completed!")
    print("\nNext steps:")
    print("1. Edit .env file with your configuration")
    print("2. Run: python validate_setup.py")
    print("3. Start service: ./run_translation.sh docker")
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n👋 Fix process interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Unexpected error: {str(e)}")
        sys.exit(1)
