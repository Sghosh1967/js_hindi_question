# 🇮🇳 Hindi Translation Service for JobSafal

A robust, scalable service for translating competitive exam questions from English to Hindi using **GPT-OSS** or **Claude API**, with parallel processing, rate limiting, and comprehensive monitoring.

## 🚀 Features

- **Dual API Support**: Choose between GPT-OSS (self-hosted) or Claude API (Anthropic)
- **Parallel Processing**: Process multiple collections simultaneously with configurable workers
- **Intelligent Rate Limiting**: Exponential backoff to prevent API rate limit errors
- **Batch Processing**: Process records in optimized batches (default: 10) to maximize throughput
- **Docker Support**: Containerized deployment with Docker Compose
- **Real-time Monitoring**: Live dashboard showing progress and system health
- **Error Recovery**: Robust error handling with retry mechanisms
- **Health Checks**: Built-in health monitoring endpoints
- **Resume Capability**: Automatically skips already translated records

## 📋 Collections Supported

The service processes the following collections:
- `delhi_police_constable_questions`
- `ibps_clerk_questions`
- `ibps_po_questions`
- `ibps_rrb_po_questions`
- `lic_aao_questions`
- `lic_ado_questions`
- `lic_assistant_questions`
- `rbi_assistant_questions`
- `rbi_grade_b_questions`
- `rrb_group_d_questions`
- `rrb_je_questions`
- `rrb_ntpc_questions`
- `sbi_clerk_questions`
- `sbi_po_questions`
- `ssc_cgl_questions`
- `ssc_chsl_questions`
- `upsc_prelims_questions`

Each collection gets a corresponding `_hindi` collection for translated content.

## 🛠 Prerequisites

- Python 3.11+
- MongoDB database
- **Choose one API:**
  - GPT-OSS server running (self-hosted)
  - Claude API key from Anthropic
- Docker and Docker Compose (for containerized deployment)

## ⚙️ Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd language_jobsafal
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment**:
   ```bash
   # For GPT-OSS
   cp config.gpt-oss.env .env
   
   # OR for Claude API
   cp config.claude.env .env
   
   # Then edit with your actual configuration
   nano .env
   ```

4. **Make scripts executable**:
   ```bash
   chmod +x run_translation.sh
   chmod +x monitoring_dashboard.py
   ```

## 🔧 Configuration

Edit the `.env` file with your settings:

```env
# GPT-OSS Configuration
GPT_OSS_URL=http://your-gpt-oss-server:8000
MODEL_NAME=your-model-name

# Processing Configuration
MAX_TOKENS=4096
TEMPERATURE=0.2
MAX_RETRIES=3
RETRY_DELAY=5
BATCH_SIZE=5
MAX_WORKERS=3
RATE_LIMIT_DELAY=2.0

# MongoDB Configuration
MONGODB_URI=mongodb://username:password@host:port
MONGODB_DATABASE=jobsafal_test

# Logging Configuration
LOG_LEVEL=INFO

# Worker Configuration
WORKER_ID=main
```

## 🚀 Usage

### Quick Start with Docker (Recommended)

1. **Start the service**:
   ```bash
   ./run_translation.sh docker
   ```

2. **Monitor progress**:
   ```bash
   # In another terminal
   python monitoring_dashboard.py
   ```

3. **Check health**:
   ```bash
   ./run_translation.sh health
   ```

### Manual Start

1. **Start the service**:
   ```bash
   ./run_translation.sh start
   ```

2. **With custom parameters**:
   ```bash
   ./run_translation.sh start --batch-size 10 --workers 2 --rate-limit 3.0
   ```

### Available Commands

```bash
# Start service locally
./run_translation.sh start [options]

# Start with Docker
./run_translation.sh docker

# Check service status
./run_translation.sh status

# Check service health
./run_translation.sh health

# View logs
./run_translation.sh logs

# Stop all services
./run_translation.sh stop

# Clean up logs and output
./run_translation.sh clean
```

### Command Options

- `--batch-size N`: Set batch size (default: 5)
- `--workers N`: Set number of workers (default: 3)
- `--rate-limit N`: Set rate limit delay in seconds (default: 2.0)
- `--collection NAME`: Process specific collection only

## 📊 Monitoring

### Real-time Dashboard

Run the monitoring dashboard to see live progress:

```bash
python monitoring_dashboard.py
```

The dashboard shows:
- Service health status
- System resource usage
- Processing statistics
- Collection-wise progress
- Overall completion percentage
- Estimated completion time

### Health Endpoints

When the service is running, you can access:

- **Health Check**: `http://localhost:8080/health`
- **Detailed Status**: `http://localhost:8080/status`

### Example Health Response

```json
{
  "status": "healthy",
  "worker_id": "main",
  "timestamp": "2024-01-15T10:30:00Z",
  "system": {
    "memory_usage_percent": 45.2,
    "cpu_usage_percent": 12.8
  },
  "stats": {
    "total_collections": 17,
    "completed_collections": 5,
    "total_records_processed": 1250,
    "total_records_translated": 1200,
    "total_records_stored": 1200,
    "errors": []
  }
}
```

## 🏗 Architecture

### Components

1. **ParallelHindiTranslationService**: Main orchestrator
2. **HindiTranslatorAsync**: Async translation service with rate limiting
3. **CollectionProcessor**: MongoDB operations and batch management
4. **RateLimiter**: Intelligent rate limiting with exponential backoff
5. **Monitoring Dashboard**: Real-time progress visualization

### Processing Flow

1. **Collection Discovery**: Identify collections needing translation
2. **Batch Creation**: Split untranslated records into batches
3. **Parallel Processing**: Process multiple collections simultaneously
4. **Rate-Limited Translation**: Translate batches with intelligent delays
5. **Storage**: Store Hindi translations in `_hindi` collections
6. **Progress Tracking**: Update statistics and monitor health

### Rate Limiting Strategy

- **Base Delay**: 2 seconds between requests (configurable)
- **Exponential Backoff**: Increase delay on consecutive errors
- **Success Recovery**: Gradually reduce delay on successful requests
- **Maximum Delay**: Cap at 60 seconds to prevent excessive waits

## 🐳 Docker Deployment

### Single Instance

```bash
docker build -t hindi-translator .
docker run -d --name hindi-translator \
  --env-file .env \
  -p 8080:8080 \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/output:/app/output \
  hindi-translator
```

### Multi-Worker Setup

Use Docker Compose for automatic multi-worker deployment:

```bash
docker-compose up -d --scale hindi-translator-worker-1=2 --scale hindi-translator-worker-2=2
```

This creates:
- 1 main coordinator
- 4 worker instances (2 of each type)
- Automatic load balancing
- Shared logging and output volumes

## 📝 Logging

Logs are stored in the `logs/` directory with the following format:

```
logs/parallel_hindi_translation_main_20240115_103000.log
logs/parallel_hindi_translation_worker-1_20240115_103000.log
```

Log levels:
- `INFO`: General processing information
- `WARNING`: Non-critical issues
- `ERROR`: Processing errors and failures
- `DEBUG`: Detailed debugging information

## 🔍 Troubleshooting

### Common Issues

1. **Rate Limit Errors**:
   - Increase `RATE_LIMIT_DELAY` in configuration
   - Reduce `BATCH_SIZE` for smaller requests
   - Check GPT-OSS server capacity

2. **MongoDB Connection Issues**:
   - Verify `MONGODB_URI` is correct
   - Check network connectivity
   - Ensure database exists

3. **Memory Issues**:
   - Reduce `MAX_WORKERS` count
   - Decrease `BATCH_SIZE`
   - Monitor system resources

4. **Translation Quality Issues**:
   - Adjust `TEMPERATURE` (lower = more consistent)
   - Modify translation prompt in code
   - Check source data quality

### Performance Tuning

For optimal performance:

```env
# High-performance setup
BATCH_SIZE=3
MAX_WORKERS=2
RATE_LIMIT_DELAY=1.5
MAX_TOKENS=3000

# Conservative setup (for limited resources)
BATCH_SIZE=2
MAX_WORKERS=1
RATE_LIMIT_DELAY=3.0
MAX_TOKENS=2000
```

### Monitoring Commands

```bash
# Check Docker container status
docker-compose ps

# View real-time logs
docker-compose logs -f

# Check resource usage
docker stats

# Restart specific service
docker-compose restart hindi-translator
```

## 📈 Performance Metrics

### Expected Throughput

With default settings:
- **Batch Size**: 10 records
- **Rate Limit**: 2 seconds
- **Workers**: 10 parallel workers

Expected processing rate: ~900 records/hour per worker

### Scaling Guidelines

| Records | Recommended Workers | Estimated Time |
|---------|-------------------|----------------|
| < 1,000 | 2-4 workers | 15-30 minutes |
| 1,000-5,000 | 4-6 workers | 30-90 minutes |
| 5,000-10,000 | 6-10 workers | 1-2 hours |
| > 10,000 | 10+ workers | 2-4 hours |

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For issues and questions:
1. Check the troubleshooting section
2. Review logs in the `logs/` directory
3. Use the monitoring dashboard for real-time insights
4. Create an issue in the repository

## 🔄 Updates and Maintenance

### Regular Maintenance

1. **Monitor disk space**: Logs can grow large over time
2. **Check translation quality**: Periodically review output
3. **Update dependencies**: Keep packages current
4. **Backup data**: Regular MongoDB backups recommended

### Updating the Service

```bash
# Stop current services
./run_translation.sh stop

# Pull latest changes
git pull origin main

# Rebuild and restart
./run_translation.sh docker
```

---

**Happy Translating! 🇮🇳✨**
# js_hindi_question
