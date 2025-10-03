# 🔧 Troubleshooting Guide - Hindi Translation Service

## Common Issues and Solutions

### 1. **PyMongo ObjectId Import Error**

**Error Message:**
```
Error getting untranslated batch from delhi_police_constable_questions: module 'pymongo' has no attribute 'ObjectId'
```

**Cause:** 
In newer versions of PyMongo, `ObjectId` is not directly available from the `pymongo` module.

**Solution:**
✅ **FIXED** - The code has been updated to import `ObjectId` from `bson.objectid` instead of `pymongo`.

**Manual Fix (if needed):**
```python
# Change this:
import pymongo
pymongo.ObjectId(id_str)

# To this:
from bson.objectid import ObjectId
ObjectId(id_str)
```

### 2. **Missing Dependencies**

**Error Message:**
```
ModuleNotFoundError: No module named 'python-dotenv'
ModuleNotFoundError: No module named 'psutil'
```

**Solution:**
```bash
# Run the fix script
python3 fix_issues.py

# Or install manually
pip install python-dotenv psutil

# Or install all requirements
pip install -r requirements.txt
```

### 3. **Environment Configuration Issues**

**Error Message:**
```
GPT_OSS_URL (not set)
```

**Solution:**
```bash
# Copy example configuration
cp config.env.example .env

# Edit with your actual values
nano .env  # or use your preferred editor
```

**Required Environment Variables:**
```env
GPT_OSS_URL=http://your-gpt-oss-server:8000
MODEL_NAME=your-model-name
MONGODB_URI=mongodb://username:password@host:port
MONGODB_DATABASE=your_database_name
```

### 4. **Permission Denied Errors**

**Error Message:**
```
Permission denied: './run_translation.sh'
```

**Solution:**
```bash
# Make scripts executable
chmod +x run_translation.sh
chmod +x monitoring_dashboard.py
chmod +x validate_setup.py
chmod +x fix_issues.py

# Or run the fix script
python3 fix_issues.py
```

### 5. **MongoDB Connection Issues**

**Error Message:**
```
ServerSelectionTimeoutError: No servers found yet
```

**Solutions:**
1. **Check MongoDB URI:**
   ```bash
   # Test connection
   mongosh "your-mongodb-uri"
   ```

2. **Verify Network Access:**
   ```bash
   # Test connectivity
   telnet mongodb-host 27017
   ```

3. **Check Firewall/Security Groups:**
   - Ensure port 27017 is open
   - Check MongoDB Atlas IP whitelist
   - Verify VPN/network connectivity

### 6. **GPT-OSS API Issues**

**Error Message:**
```
Connection refused to GPT-OSS server
```

**Solutions:**
1. **Check GPT-OSS Server Status:**
   ```bash
   curl http://your-gpt-oss-server:8000/health
   ```

2. **Verify API URL:**
   ```bash
   # Test basic connectivity
   curl -I http://your-gpt-oss-server:8000
   ```

3. **Check Rate Limits:**
   - Increase `RATE_LIMIT_DELAY` in .env
   - Reduce `BATCH_SIZE` for smaller requests

### 7. **Docker Issues**

**Error Message:**
```
docker: command not found
docker-compose: command not found
```

**Solutions:**
1. **Install Docker:**
   ```bash
   # macOS
   brew install docker docker-compose
   
   # Ubuntu/Debian
   sudo apt-get install docker.io docker-compose
   
   # CentOS/RHEL
   sudo yum install docker docker-compose
   ```

2. **Start Docker Service:**
   ```bash
   sudo systemctl start docker
   sudo systemctl enable docker
   ```

### 8. **Memory/Resource Issues**

**Error Message:**
```
MemoryError: Unable to allocate memory
```

**Solutions:**
1. **Reduce Resource Usage:**
   ```env
   # In .env file
   BATCH_SIZE=2
   MAX_WORKERS=1
   MAX_TOKENS=2000
   ```

2. **Monitor Resources:**
   ```bash
   # Check memory usage
   free -h
   
   # Check disk space
   df -h
   
   # Monitor processes
   top
   ```

### 9. **Translation Quality Issues**

**Symptoms:**
- Incomplete translations
- Malformed JSON responses
- Missing fields

**Solutions:**
1. **Adjust Model Parameters:**
   ```env
   TEMPERATURE=0.1  # More consistent
   MAX_TOKENS=4096  # Ensure enough tokens
   ```

2. **Check Source Data:**
   ```bash
   # Validate source records
   python3 -c "
   from pymongo import MongoClient
   client = MongoClient('your-uri')
   db = client['your-db']
   sample = db['collection'].find_one()
   print(sample)
   "
   ```

### 10. **Service Health Issues**

**Error Message:**
```
Service unhealthy (HTTP 503)
```

**Solutions:**
1. **Check Service Status:**
   ```bash
   ./run_translation.sh health
   ./run_translation.sh status
   ```

2. **View Logs:**
   ```bash
   ./run_translation.sh logs
   # Or directly
   tail -f logs/*.log
   ```

3. **Restart Services:**
   ```bash
   ./run_translation.sh stop
   ./run_translation.sh docker
   ```

## 🛠 Quick Fix Commands

### Run All Fixes
```bash
# Comprehensive fix
python3 fix_issues.py

# Validate setup
python3 validate_setup.py
```

### Manual Fixes
```bash
# Install dependencies
pip install -r requirements.txt

# Fix permissions
chmod +x *.sh *.py

# Create environment
cp config.env.example .env

# Create directories
mkdir -p logs output config
```

### Restart Everything
```bash
# Stop all services
./run_translation.sh stop
docker-compose down

# Clean restart
./run_translation.sh docker
```

## 📊 Monitoring and Debugging

### Real-time Monitoring
```bash
# Start monitoring dashboard
python3 monitoring_dashboard.py

# Check health endpoint
curl http://localhost:8080/health

# Get detailed status
curl http://localhost:8080/status | python3 -m json.tool
```

### Log Analysis
```bash
# View recent errors
grep -i error logs/*.log | tail -20

# Monitor progress
tail -f logs/*.log | grep -i "processing\|translated\|stored"

# Check specific collection
grep "collection_name" logs/*.log
```

### Performance Monitoring
```bash
# System resources
htop
# or
python3 -c "import psutil; print(f'CPU: {psutil.cpu_percent()}%, Memory: {psutil.virtual_memory().percent}%')"

# Docker stats
docker stats

# MongoDB operations
# Connect to MongoDB and run: db.currentOp()
```

## 🚨 Emergency Procedures

### Complete Reset
```bash
# Stop everything
./run_translation.sh stop
docker-compose down -v

# Clean logs
rm -rf logs/*

# Reset environment
rm .env
cp config.env.example .env

# Rebuild and restart
./run_translation.sh docker
```

### Data Recovery
```bash
# Check translated records
python3 -c "
from pymongo import MongoClient
client = MongoClient('your-uri')
db = client['your-db']
for collection in ['collection_name_hindi']:
    count = db[collection].count_documents({})
    print(f'{collection}: {count} records')
"
```

### Backup Before Major Changes
```bash
# Backup MongoDB collections
mongodump --uri="your-mongodb-uri" --db=your-database

# Backup configuration
cp .env .env.backup
cp -r logs logs.backup
```

## 📞 Getting Help

If you're still experiencing issues:

1. **Check the logs** in `logs/` directory
2. **Run the validation script**: `python3 validate_setup.py`
3. **Try the fix script**: `python3 fix_issues.py`
4. **Monitor the dashboard**: `python3 monitoring_dashboard.py`
5. **Check system resources** and available disk space
6. **Verify network connectivity** to MongoDB and GPT-OSS

For persistent issues, provide:
- Error messages from logs
- Output of `python3 validate_setup.py`
- System information (OS, Python version, available memory)
- Configuration details (without sensitive information)
