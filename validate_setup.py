#!/usr/bin/env python3
"""
Setup Validation Script for Hindi Translation Service
Checks if all dependencies and configurations are properly set up
"""

import os
import sys
import json
import importlib
from pathlib import Path
from typing import List, Dict, Tuple

def check_python_version() -> Tuple[bool, str]:
    """Check if Python version is compatible"""
    version = sys.version_info
    if version.major == 3 and version.minor >= 11:
        return True, f"✅ Python {version.major}.{version.minor}.{version.micro}"
    else:
        return False, f"❌ Python {version.major}.{version.minor}.{version.micro} (requires 3.11+)"

def check_dependencies() -> List[Tuple[bool, str]]:
    """Check if required dependencies are installed"""
    required_packages = [
        ('requests', 'requests'),
        ('pymongo', 'pymongo'),
        ('bson.objectid', 'bson (ObjectId)'),
        ('dotenv', 'python-dotenv'),
        ('aiohttp', 'aiohttp'),
        ('tenacity', 'tenacity'),
        ('pydantic', 'pydantic'),
        ('fastapi', 'fastapi'),
        ('uvicorn', 'uvicorn'),
        ('psutil', 'psutil'),
        ('anthropic', 'anthropic (for Claude API)')
    ]
    
    results = []
    for module_name, display_name in required_packages:
        try:
            importlib.import_module(module_name)
            results.append((True, f"✅ {display_name}"))
        except ImportError:
            results.append((False, f"❌ {display_name} (not installed)"))
    
    return results

def check_files() -> List[Tuple[bool, str]]:
    """Check if required files exist"""
    required_files = [
        'parallel_hindi_translator.py',
        'monitoring_dashboard.py',
        'run_translation.sh',
        'Dockerfile',
        'docker-compose.yml',
        'requirements.txt',
        'config.env.example'
    ]
    
    results = []
    for file in required_files:
        if Path(file).exists():
            results.append((True, f"✅ {file}"))
        else:
            results.append((False, f"❌ {file} (missing)"))
    
    return results

def check_directories() -> List[Tuple[bool, str]]:
    """Check if required directories exist or can be created"""
    required_dirs = ['logs', 'output', 'config']
    results = []
    
    for dir_name in required_dirs:
        dir_path = Path(dir_name)
        if dir_path.exists():
            results.append((True, f"✅ {dir_name}/ (exists)"))
        else:
            try:
                dir_path.mkdir(exist_ok=True)
                results.append((True, f"✅ {dir_name}/ (created)"))
            except Exception as e:
                results.append((False, f"❌ {dir_name}/ (cannot create: {str(e)})"))
    
    return results

def check_environment() -> List[Tuple[bool, str]]:
    """Check environment configuration"""
    results = []
    
    # Check if .env file exists
    if Path('.env').exists():
        results.append((True, "✅ .env file exists"))
        
        # Load and check required variables
        from dotenv import load_dotenv
        load_dotenv()
        
        # Check API provider first
        api_provider = os.getenv('API_PROVIDER', 'gpt-oss').lower()
        
        # Base required variables
        required_vars = [
            'MODEL_NAME',
            'MONGODB_URI',
            'MONGODB_DATABASE'
        ]
        
        # Add provider-specific variables
        if api_provider == 'claude':
            required_vars.append('CLAUDE_API_KEY')
        else:  # gpt-oss
            required_vars.append('GPT_OSS_URL')
        
        for var in required_vars:
            value = os.getenv(var)
            if value:
                # Mask sensitive information
                if 'URI' in var or 'URL' in var:
                    masked_value = value[:10] + "..." if len(value) > 10 else value
                    results.append((True, f"✅ {var}={masked_value}"))
                else:
                    results.append((True, f"✅ {var}={value}"))
            else:
                results.append((False, f"❌ {var} (not set)"))
    else:
        results.append((False, "❌ .env file missing (copy from config.env.example)"))
    
    return results

def check_docker() -> List[Tuple[bool, str]]:
    """Check Docker availability"""
    results = []
    
    # Check if docker command exists
    docker_available = os.system('docker --version > /dev/null 2>&1') == 0
    if docker_available:
        results.append((True, "✅ Docker is available"))
        
        # Check if docker-compose exists
        compose_available = os.system('docker-compose --version > /dev/null 2>&1') == 0
        if compose_available:
            results.append((True, "✅ Docker Compose is available"))
        else:
            results.append((False, "❌ Docker Compose not available"))
    else:
        results.append((False, "❌ Docker not available"))
    
    return results

def check_permissions() -> List[Tuple[bool, str]]:
    """Check file permissions"""
    results = []
    
    executable_files = ['run_translation.sh', 'monitoring_dashboard.py']
    
    for file in executable_files:
        if Path(file).exists():
            if os.access(file, os.X_OK):
                results.append((True, f"✅ {file} is executable"))
            else:
                results.append((False, f"❌ {file} is not executable (run: chmod +x {file})"))
        else:
            results.append((False, f"❌ {file} does not exist"))
    
    return results

def print_section(title: str, results: List[Tuple[bool, str]]):
    """Print a section of validation results"""
    print(f"\n{title}")
    print("=" * len(title))
    
    for success, message in results:
        print(f"  {message}")
    
    failed_count = sum(1 for success, _ in results if not success)
    if failed_count == 0:
        print(f"  🎉 All {len(results)} checks passed!")
    else:
        print(f"  ⚠️  {failed_count} out of {len(results)} checks failed")

def main():
    """Main validation function"""
    print("🔍 HINDI TRANSLATION SERVICE - SETUP VALIDATION")
    print("=" * 60)
    
    all_results = []
    
    # Python version check
    python_result = check_python_version()
    print_section("Python Version", [python_result])
    all_results.append(python_result)
    
    # Dependencies check
    dep_results = check_dependencies()
    print_section("Python Dependencies", dep_results)
    all_results.extend(dep_results)
    
    # Files check
    file_results = check_files()
    print_section("Required Files", file_results)
    all_results.extend(file_results)
    
    # Directories check
    dir_results = check_directories()
    print_section("Required Directories", dir_results)
    all_results.extend(dir_results)
    
    # Environment check
    env_results = check_environment()
    print_section("Environment Configuration", env_results)
    all_results.extend(env_results)
    
    # Docker check
    docker_results = check_docker()
    print_section("Docker Setup", docker_results)
    all_results.extend(docker_results)
    
    # Permissions check
    perm_results = check_permissions()
    print_section("File Permissions", perm_results)
    all_results.extend(perm_results)
    
    # Final summary
    total_checks = len(all_results)
    failed_checks = sum(1 for success, _ in all_results if not success)
    passed_checks = total_checks - failed_checks
    
    print(f"\n{'VALIDATION SUMMARY':=^60}")
    print(f"Total Checks: {total_checks}")
    print(f"Passed: {passed_checks}")
    print(f"Failed: {failed_checks}")
    
    if failed_checks == 0:
        print("\n🎉 ALL CHECKS PASSED! Your setup is ready to go!")
        print("\nNext steps:")
        print("1. Review your .env configuration")
        print("2. Start the service: ./run_translation.sh docker")
        print("3. Monitor progress: python monitoring_dashboard.py")
        sys.exit(0)
    else:
        print(f"\n⚠️  {failed_checks} ISSUES FOUND. Please fix them before running the service.")
        print("\nCommon fixes:")
        print("1. Install missing dependencies: pip install -r requirements.txt")
        print("2. Copy environment file: cp config.env.example .env")
        print("3. Make scripts executable: chmod +x run_translation.sh monitoring_dashboard.py")
        print("4. Install Docker if needed")
        sys.exit(1)

if __name__ == "__main__":
    main()
