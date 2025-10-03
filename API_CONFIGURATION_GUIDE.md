# 🔧 API Configuration Guide

The Hindi Translation Service now supports both **GPT-OSS** and **Claude API**. You can choose which API to use by setting the `API_PROVIDER` environment variable.

## 🚀 Quick Setup

### Option 1: Using GPT-OSS (Default)

1. **Copy the GPT-OSS configuration:**
   ```bash
   cp config.gpt-oss.env .env
   ```

2. **Edit your configuration:**
   ```bash
   nano .env  # or use your preferred editor
   ```

3. **Set your GPT-OSS details:**
   ```env
   API_PROVIDER=gpt-oss
   GPT_OSS_URL=http://your-gpt-oss-server:8000
   MODEL_NAME=your-gpt-oss-model-name
   ```

### Option 2: Using Claude API

1. **Copy the Claude configuration:**
   ```bash
   cp config.claude.env .env
   ```

2. **Edit your configuration:**
   ```bash
   nano .env  # or use your preferred editor
   ```

3. **Set your Claude API details:**
   ```env
   API_PROVIDER=claude
   CLAUDE_API_KEY=your-claude-api-key-here
   MODEL_NAME=claude-3-5-sonnet-20241022
   ```

## 📋 Configuration Details

### Environment Variables

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `API_PROVIDER` | Yes | Choose API provider | `gpt-oss` or `claude` |
| `GPT_OSS_URL` | If using GPT-OSS | GPT-OSS server URL | `http://localhost:8000` |
| `CLAUDE_API_KEY` | If using Claude | Claude API key | `sk-ant-api03-...` |
| `CLAUDE_BASE_URL` | Optional | Claude API base URL | `https://api.anthropic.com` |
| `MODEL_NAME` | Yes | Model to use | See model options below |

### Model Options

#### GPT-OSS Models
- Use whatever model name your GPT-OSS server supports
- Common examples: `gpt-oss`, `llama-2`, `mistral`, etc.

#### Claude Models
- `claude-3-5-sonnet-20241022` (Recommended - Latest Sonnet)
- `claude-3-5-haiku-20241022` (Faster, cheaper)
- `claude-3-opus-20240229` (Most capable, slower)

## 🔄 Switching Between APIs

You can easily switch between APIs by changing your `.env` file:

### Switch to Claude:
```env
API_PROVIDER=claude
CLAUDE_API_KEY=your-claude-api-key
MODEL_NAME=claude-3-5-sonnet-20241022
```

### Switch to GPT-OSS:
```env
API_PROVIDER=gpt-oss
GPT_OSS_URL=http://your-gpt-oss-server:8000
MODEL_NAME=your-gpt-oss-model
```

Then restart the service:
```bash
./run_translation.sh stop
./run_translation.sh docker
```

## 💰 Cost Considerations

### Claude API Pricing (Approximate)
- **Claude 3.5 Sonnet**: $3 per 1M input tokens, $15 per 1M output tokens
- **Claude 3.5 Haiku**: $0.25 per 1M input tokens, $1.25 per 1M output tokens

### GPT-OSS
- **Cost**: Depends on your self-hosted setup
- **Advantage**: No per-token charges once set up

### Cost Estimation for Your Data (~7,712 records)

#### Using Claude 3.5 Sonnet:
- **Input tokens**: ~7,712 records × 500 tokens ≈ 3.9M tokens
- **Output tokens**: ~7,712 records × 300 tokens ≈ 2.3M tokens
- **Estimated cost**: (3.9M × $3) + (2.3M × $15) = ~$46

#### Using Claude 3.5 Haiku:
- **Estimated cost**: (3.9M × $0.25) + (2.3M × $1.25) = ~$4

## ⚡ Performance Comparison

| API | Speed | Quality | Cost | Reliability |
|-----|-------|---------|------|-------------|
| **GPT-OSS** | Depends on setup | Varies by model | Low (self-hosted) | Depends on setup |
| **Claude 3.5 Sonnet** | Fast | Excellent | Medium | High |
| **Claude 3.5 Haiku** | Very Fast | Good | Low | High |

## 🛠 Configuration Examples

### Complete GPT-OSS Configuration
```env
# API Configuration
API_PROVIDER=gpt-oss
GPT_OSS_URL=http://192.168.1.100:8000
MODEL_NAME=llama-2-70b

# Processing Configuration
MAX_TOKENS=4096
TEMPERATURE=0.2
MAX_RETRIES=3
RETRY_DELAY=5
BATCH_SIZE=10
MAX_WORKERS=10
RATE_LIMIT_DELAY=2.0

# MongoDB Configuration
MONGODB_URI=mongodb://admin:password@localhost:27017
MONGODB_DATABASE=jobsafal_test
```

### Complete Claude Configuration
```env
# API Configuration
API_PROVIDER=claude
CLAUDE_API_KEY=sk-ant-api03-your-key-here
CLAUDE_BASE_URL=https://api.anthropic.com
MODEL_NAME=claude-3-5-sonnet-20241022

# Processing Configuration
MAX_TOKENS=4096
TEMPERATURE=0.2
MAX_RETRIES=3
RETRY_DELAY=5
BATCH_SIZE=10
MAX_WORKERS=10
RATE_LIMIT_DELAY=2.0

# MongoDB Configuration
MONGODB_URI=mongodb://admin:password@localhost:27017
MONGODB_DATABASE=jobsafal_test
```

## 🔍 Validation

After configuring, validate your setup:

```bash
python3 validate_setup.py
```

This will check:
- ✅ Required dependencies are installed
- ✅ API provider is correctly configured
- ✅ Required environment variables are set
- ✅ API connectivity (if possible)

## 🚨 Troubleshooting

### Common Issues

#### 1. **Claude API Key Issues**
```
Error: CLAUDE_API_KEY environment variable is required for Claude API
```
**Solution**: Set your Claude API key in `.env`:
```env
CLAUDE_API_KEY=sk-ant-api03-your-actual-key-here
```

#### 2. **GPT-OSS Connection Issues**
```
Error: GPT_OSS_URL environment variable is required for GPT-OSS API
```
**Solution**: Set your GPT-OSS server URL:
```env
GPT_OSS_URL=http://your-server:8000
```

#### 3. **Invalid API Provider**
```
Error: Unsupported API_PROVIDER: xyz. Use 'gpt-oss' or 'claude'
```
**Solution**: Use only supported providers:
```env
API_PROVIDER=claude  # or gpt-oss
```

#### 4. **Missing Anthropic Package**
```
Warning: anthropic package not installed. Claude API will not be available.
```
**Solution**: Install the package:
```bash
pip install anthropic==0.34.2
# or
pip install -r requirements.txt
```

### Testing Your Configuration

#### Test GPT-OSS Connection:
```bash
curl -X POST http://your-gpt-oss-server:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "your-model",
    "messages": [{"role": "user", "content": "Hello"}],
    "max_tokens": 10
  }'
```

#### Test Claude API Connection:
```bash
curl -X POST https://api.anthropic.com/v1/messages \
  -H "Content-Type: application/json" \
  -H "x-api-key: your-claude-api-key" \
  -H "anthropic-version: 2023-06-01" \
  -d '{
    "model": "claude-3-5-sonnet-20241022",
    "max_tokens": 10,
    "messages": [{"role": "user", "content": "Hello"}]
  }'
```

## 📊 Monitoring API Usage

The monitoring dashboard shows which API is being used:

```bash
python3 monitoring_dashboard.py
```

Look for:
- **API Provider**: Shows current provider (GPT-OSS or Claude)
- **Model**: Shows which model is being used
- **Success Rate**: API call success percentage
- **Error Messages**: Any API-specific errors

## 🔄 Migration Between APIs

### From GPT-OSS to Claude:
1. Get Claude API key from [Anthropic Console](https://console.anthropic.com/)
2. Update `.env` file:
   ```env
   API_PROVIDER=claude
   CLAUDE_API_KEY=your-key
   MODEL_NAME=claude-3-5-sonnet-20241022
   ```
3. Restart service: `./run_translation.sh docker`

### From Claude to GPT-OSS:
1. Ensure GPT-OSS server is running
2. Update `.env` file:
   ```env
   API_PROVIDER=gpt-oss
   GPT_OSS_URL=http://your-server:8000
   MODEL_NAME=your-gpt-oss-model
   ```
3. Restart service: `./run_translation.sh docker`

## 🎯 Recommendations

### For Development/Testing:
- **Use**: Claude 3.5 Haiku (fast, cheap)
- **Configuration**: Lower batch size (5-8 records)

### For Production (Cost-Conscious):
- **Use**: GPT-OSS with good model
- **Configuration**: Higher batch size (10-15 records)

### For Production (Quality-First):
- **Use**: Claude 3.5 Sonnet
- **Configuration**: Balanced settings (10 records)

### For Maximum Speed:
- **Use**: Claude 3.5 Haiku or fast GPT-OSS model
- **Configuration**: Higher workers (15+), smaller batches (5-8)

The service will automatically handle the API differences and provide the same high-quality Hindi translations regardless of which provider you choose!
