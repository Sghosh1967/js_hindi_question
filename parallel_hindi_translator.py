import os
import sys
import json
import logging
import time
import asyncio
import signal
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Set
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from queue import Queue, Empty
import psutil

import requests
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ServerSelectionTimeoutError
from bson.objectid import ObjectId
import pymongo
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import aiohttp
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

# Try to import anthropic for Claude API support
try:
    from anthropic import Anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    print("Warning: anthropic package not installed. Claude API will not be available.")

load_dotenv()

# API Configuration
API_PROVIDER = os.getenv("API_PROVIDER", "gpt-oss").lower()  # "gpt-oss" or "claude"
GPT_OSS_URL = os.getenv("GPT_OSS_URL", "")
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY", "")
CLAUDE_BASE_URL = os.getenv("CLAUDE_BASE_URL", "https://api.anthropic.com")
MODEL_NAME = os.getenv("MODEL_NAME", "")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", 4096))
TEMPERATURE = float(os.getenv("TEMPERATURE", 0.2))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", 3))
RETRY_DELAY = int(os.getenv("RETRY_DELAY", 5))
BATCH_SIZE = int(os.getenv("BATCH_SIZE", 10))
MAX_WORKERS = int(os.getenv("MAX_WORKERS", 10))
RATE_LIMIT_DELAY = float(os.getenv("RATE_LIMIT_DELAY", 2.0))
WORKER_ID = os.getenv("WORKER_ID", "main")

# MongoDB Configuration
MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "")

# All available collections
ALL_COLLECTIONS = [
    "delhi_police_constable_questions",
    "ibps_clerk_questions",
    "ibps_po_questions",
    "ibps_rrb_po_questions",
    "lic_aao_questions",
    "lic_ado_questions",
    "lic_assistant_questions",
    "rbi_assistant_questions",
    "rbi_grade_b_questions",
    "rrb_group_d_questions",
    "rrb_je_questions",
    "rrb_ntpc_questions",
    "sbi_clerk_questions",
    "sbi_po_questions",
    "ssc_cgl_questions",
    "ssc_chsl_questions",
    "upsc_prelims_questions"
]

def get_worker_collections(worker_id: str, total_workers: int = 5) -> List[str]:
    """Assign collections to workers for distributed processing"""
    # Remove Hindi collections (they are targets, not sources)
    source_collections = [c for c in ALL_COLLECTIONS if not c.endswith("_hindi")]
    
    # Distribute collections among workers
    collections_per_worker = len(source_collections) // total_workers
    remainder = len(source_collections) % total_workers
    
    worker_mapping = {
        "main": 0,
        "worker-1": 1,
        "worker-2": 2,
        "worker-3": 3,
        "worker-4": 4
    }
    
    worker_index = worker_mapping.get(worker_id, 0)
    
    # Calculate start and end indices for this worker
    start_idx = worker_index * collections_per_worker
    end_idx = start_idx + collections_per_worker
    
    # Distribute remainder collections to first few workers
    if worker_index < remainder:
        start_idx += worker_index
        end_idx += worker_index + 1
    else:
        start_idx += remainder
        end_idx += remainder
    
    assigned_collections = source_collections[start_idx:end_idx]
    return assigned_collections

# Get collections for this specific worker
COLLECTIONS_TO_PROCESS = get_worker_collections(WORKER_ID)

@dataclass
class TranslationTask:
    """Represents a translation task for a collection"""
    collection_name: str
    batch_records: List[Dict]
    batch_id: str
    priority: int = 1
    retry_count: int = 0
    created_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now(timezone.utc)

@dataclass
class ProcessingStats:
    """Statistics for processing"""
    total_collections: int = 0
    completed_collections: int = 0
    total_records_processed: int = 0
    total_records_translated: int = 0
    total_records_stored: int = 0
    errors: List[Dict] = None
    start_time: datetime = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.start_time is None:
            self.start_time = datetime.now(timezone.utc)

class RateLimiter:
    """Intelligent rate limiter with exponential backoff"""
    
    def __init__(self, base_delay: float = 1.0, max_delay: float = 60.0):
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.current_delay = base_delay
        self.last_request_time = 0
        self.consecutive_errors = 0
        self.lock = threading.Lock()
    
    async def wait(self):
        """Wait before making next request"""
        with self.lock:
            now = time.time()
            time_since_last = now - self.last_request_time
            
            if time_since_last < self.current_delay:
                wait_time = self.current_delay - time_since_last
                await asyncio.sleep(wait_time)
            
            self.last_request_time = time.time()
    
    def on_success(self):
        """Called when request succeeds"""
        with self.lock:
            self.consecutive_errors = 0
            # Gradually reduce delay on success
            self.current_delay = max(self.base_delay, self.current_delay * 0.9)
    
    def on_error(self):
        """Called when request fails"""
        with self.lock:
            self.consecutive_errors += 1
            # Exponential backoff on errors
            self.current_delay = min(
                self.max_delay,
                self.base_delay * (2 ** self.consecutive_errors)
            )

class HindiTranslatorAsync:
    """Async Hindi translation service with rate limiting - supports both GPT-OSS and Claude API"""
    
    def __init__(self, rate_limiter: RateLimiter):
        self.api_provider = API_PROVIDER
        self.gpt_oss_url = GPT_OSS_URL
        self.claude_api_key = CLAUDE_API_KEY
        self.claude_base_url = CLAUDE_BASE_URL
        self.model = MODEL_NAME
        self.max_tokens = MAX_TOKENS
        self.temperature = TEMPERATURE
        self.rate_limiter = rate_limiter
        self.session = None
        self.claude_client = None
        
        # Initialize Claude client if using Claude API
        if self.api_provider == "claude":
            if not ANTHROPIC_AVAILABLE:
                raise ValueError("Anthropic package not installed. Install with: pip install anthropic")
            if not self.claude_api_key:
                raise ValueError("CLAUDE_API_KEY environment variable is required for Claude API")
            
            # Initialize Claude client with proper parameters
            try:
                if self.claude_base_url and self.claude_base_url != "https://api.anthropic.com":
                    self.claude_client = Anthropic(
                        api_key=self.claude_api_key,
                        base_url=self.claude_base_url
                    )
                else:
                    self.claude_client = Anthropic(
                        api_key=self.claude_api_key
                    )
            except Exception as e:
                logging.error(f"Failed to initialize Claude client: {str(e)}")
                raise ValueError(f"Failed to initialize Claude client: {str(e)}")
        elif self.api_provider == "gpt-oss":
            if not self.gpt_oss_url:
                raise ValueError("GPT_OSS_URL environment variable is required for GPT-OSS API")
        else:
            raise ValueError(f"Unsupported API_PROVIDER: {self.api_provider}. Use 'gpt-oss' or 'claude'")
        
    async def __aenter__(self):
        """Async context manager entry"""
        connector = aiohttp.TCPConnector(limit=10, limit_per_host=5)
        timeout = aiohttp.ClientTimeout(total=300)
        self.session = aiohttp.ClientSession(connector=connector, timeout=timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    def _create_hindi_batch_prompt(self, records: List[Dict]) -> str:
        """Create batch translation prompt (English → Hindi) returning Hindi-only records."""
        # Keep only the keys expected by the translator to reduce token load
        minimized = []
        for r in records:
            obj = {
                k: r.get(k) for k in [
                    "question", "options", "answer", "explanation",
                    "grade", "exam_name", "exam_category", "exam_sub_category",
                    "svg_code", "svg_explanation", "options_svg"
                ] if k in r
            }
            # Carry `_id` as source reference if present
            if r.get("_id"):
                obj["_id"] = str(r["_id"]) 
            minimized.append(obj)

        input_array = json.dumps(minimized, ensure_ascii=False)

        # Get subject name from first record for context
        subject_name = records[0].get("exam_sub_category", "General") if records else "General"

        prompt = f"""
You are a bilingual (English↔Hindi) competitive‑exam content translator.

GOAL
- Convert an array of English question records into Hindi for a separate Hindi database.

INPUT
- A JSON array of objects (each like your English schema).

OUTPUT
- Return exactly ONE JSON array of the same length and order.
- For each item:
  - Keep the SAME keys as input, except:
    - Omit `_id`. If present, copy to `"source_id"` as a string.
  - Translate values for: `question`, `options[]`, `answer`, `explanation`, `svg_explanation`, `exam_category`, `exam_sub_category`, and human‑readable text inside `svg_code` `<text>` nodes.
  - Keep `grade`, `exam_name`, `question_hash`, `exam_type`, and `tier` unchanged.
- Do not add/remove fields. No extra commentary. Return strict JSON only.

STYLE
- Formal, concise exam Hindi for {subject_name}.
- Keep Arabic digits 0–9. Preserve symbols/units/variables exactly: cm, kg, km, m/s, π, r, h, %, ×, =, >, <.
- Preserve option labels exactly (e.g., "(a) 10 cm" stays "(a) 10 cm").
- In `answer`, replace leading "Ans." or "Answer" with "उत्तर" and keep the rest intact. If it says "Option 2 : 9", keep that wording.
- Mirror math steps; do not change numbers or results.

SVG RULES
- Only translate ordinary words inside `<text>…</text>`; do NOT translate variables (r, h), numbers, or units.
- Do not alter any SVG attributes/structure.

CANONICAL CATEGORY TRANSLATIONS (use when applicable)
- Quantitative Aptitude → परिमाणात्मक अभिरुचि
- Mensuration → क्षेत्रमिति
- Reasoning Ability → तार्किक क्षमता
- Missing Number in Diagram → आरेख में लुप्त संख्या
- Data Interpretation → डाटा व्याख्या
(If a category isn't listed, translate literally and concisely.)

VALIDATION PER ITEM
- Ensure `answer` still corresponds to the same option/value as in source.
- If a field is missing in input, pass it through as is.

OUTPUT FORMAT
- Return only the JSON array. No prose, no markdown.

INPUT ARRAY:
{input_array}
"""
        return prompt

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError, Exception))
    )
    async def translate_records_to_hindi(self, records: List[Dict]) -> List[Dict]:
        """Translate a list of English question records to Hindi using GPT-OSS or Claude API."""
        if not records:
            return []

        await self.rate_limiter.wait()
        
        prompt = self._create_hindi_batch_prompt(records)
        
        try:
            if self.api_provider == "claude":
                content = await self._translate_with_claude(prompt)
            else:  # gpt-oss
                content = await self._translate_with_gpt_oss(prompt)
            
            translated = self._extract_json_from_response(content)
            self.rate_limiter.on_success()
            return translated if isinstance(translated, list) else []
                
        except Exception as e:
            self.rate_limiter.on_error()
            logging.error(f"Hindi translation error ({self.api_provider}): {str(e)}")
            raise
    
    async def _translate_with_claude(self, prompt: str) -> str:
        """Translate using Claude API"""
        try:
            logging.info(f"Making Claude API request with model: {self.model}")
            
            # Make the API call directly (Claude client is thread-safe)
            response = self.claude_client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            # Debug logging for response structure
            logging.info(f"Claude response type: {type(response)}")
            logging.info(f"Claude response content type: {type(response.content)}")
            logging.info(f"Claude response content length: {len(response.content)}")
            
            if response.content and len(response.content) > 0:
                content_text = response.content[0].text
                logging.info(f"Response text length: {len(content_text)} characters")
                logging.info(f"Response preview: {content_text[:200]}...")
                logging.info(f"Claude API translation completed successfully")
                return content_text
            else:
                logging.error("Claude response content is empty or None")
                return ""
                
        except Exception as e:
            logging.error(f"Claude API error: {str(e)}")
            logging.error(f"Claude client type: {type(self.claude_client)}")
            logging.error(f"API provider: {self.api_provider}")
            raise
    
    async def _translate_with_gpt_oss(self, prompt: str) -> str:
        """Translate using GPT-OSS API"""
        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "stream": False
        }

        try:
            headers = {"Content-Type": "application/json"}
            if "ngrok" in self.gpt_oss_url.lower():
                headers["ngrok-skip-browser-warning"] = "true"
            
            async with self.session.post(
                f"{self.gpt_oss_url}/v1/chat/completions",
                json=payload,
                headers=headers
            ) as response:
                response.raise_for_status()
                content_json = await response.json()
                content = content_json["choices"][0]["message"]["content"]
                logging.info(f"GPT-OSS API translation completed successfully")
                return content
                
        except Exception as e:
            logging.error(f"GPT-OSS API error: {str(e)}")
            raise
    
    def _extract_json_from_response(self, content: str) -> List[Dict]:
        """Extract and parse JSON from AI response with improved error handling"""
        try:
            # Debug logging for input content
            logging.info(f"Extracting JSON from response content length: {len(content)} characters")
            logging.info(f"Content preview: {content[:500]}...")
            
            # Clean the content first
            content = content.strip()
            
            # Find JSON array in the response
            start_idx = content.find('[')
            end_idx = content.rfind(']') + 1
            
            logging.info(f"JSON array indices: start={start_idx}, end={end_idx}")
            
            if start_idx == -1 or end_idx == 0:
                logging.error("No JSON array found in response")
                logging.error(f"Full response content: {content}")
                return []
            
            json_str = content[start_idx:end_idx]
            
            # Validate response size to prevent memory issues
            if len(json_str) > 1000000:  # 1MB limit
                logging.error(f"Response too large: {len(json_str)} characters")
                return []
            
            # Try to parse JSON directly
            try:
                questions = json.loads(json_str)
                if isinstance(questions, list):
                    # Validate that list contains dictionaries
                    if questions and not all(isinstance(q, dict) for q in questions):
                        logging.error("Response list contains non-dictionary items")
                        return []
                    
                    # Validate number of questions
                    if len(questions) > 100:  # Reasonable limit
                        logging.warning(f"Too many questions generated: {len(questions)}, limiting to 100")
                        return questions[:100]
                    return questions
                else:
                    logging.error(f"Response is not a list: {type(questions)}")
                    return []
            except json.JSONDecodeError as e:
                logging.error(f"Failed to parse JSON response: {e}")
                logging.error(f"Response content: {content[:1000]}...")
                return []
                
        except Exception as e:
            logging.error(f"Error extracting JSON: {str(e)}")
            return []

class CollectionProcessor:
    """Processes individual collections with coordination"""
    
    def __init__(self, mongodb_uri: str, database_name: str):
        self.mongodb_uri = mongodb_uri
        self.database_name = database_name
        self.client = None
        self.db = None
        self.processed_collections: Set[str] = set()
        self.lock = threading.Lock()
        
    def connect(self):
        """Connect to MongoDB"""
        try:
            self.client = MongoClient(self.mongodb_uri, serverSelectionTimeoutMS=5000)
            self.client.server_info()  # Test connection
            self.db = self.client[self.database_name]
            logging.info(f"Connected to MongoDB: {self.database_name}")
        except Exception as e:
            logging.error(f"Failed to connect to MongoDB: {str(e)}")
            raise
    
    def disconnect(self):
        """Disconnect from MongoDB"""
        if self.client:
            self.client.close()
            logging.info("Disconnected from MongoDB")
    
    def get_collection_status(self, collection_name: str) -> Dict:
        """Get status of a collection"""
        try:
            english_collection = self.db[collection_name]
            hindi_collection_name = f"{collection_name}_hindi"
            hindi_collection = self.db[hindi_collection_name]
            
            # Count total English questions
            total_english = english_collection.count_documents({})
            
            # Count existing Hindi translations
            total_hindi = hindi_collection.count_documents({})
            
            # Get translated source IDs
            translated_ids = set()
            try:
                hindi_docs = hindi_collection.find({}, {"source_id": 1})
                translated_ids = {str(doc.get("source_id")) for doc in hindi_docs if doc.get("source_id")}
            except Exception as e:
                logging.warning(f"Could not get translated IDs for {collection_name}: {str(e)}")
            
            return {
                "collection_name": collection_name,
                "total_english": total_english,
                "total_hindi": total_hindi,
                "translated_ids": translated_ids,
                "remaining": total_english - len(translated_ids),
                "completion_percentage": (len(translated_ids) / total_english * 100) if total_english > 0 else 0
            }
        except Exception as e:
            logging.error(f"Error getting status for {collection_name}: {str(e)}")
            return {
                "collection_name": collection_name,
                "error": str(e),
                "total_english": 0,
                "total_hindi": 0,
                "translated_ids": set(),
                "remaining": 0,
                "completion_percentage": 0
            }
    
    def get_untranslated_batch(self, collection_name: str, batch_size: int, skip: int = 0) -> List[Dict]:
        """Get a batch of untranslated records"""
        try:
            status = self.get_collection_status(collection_name)
            translated_ids = status["translated_ids"]
            
            english_collection = self.db[collection_name]
            
            # Build query to exclude already translated records
            query = {}
            if translated_ids:
                query["_id"] = {"$nin": [ObjectId(id_str) for id_str in translated_ids if ObjectId.is_valid(id_str)]}
            
            # Get batch
            cursor = english_collection.find(query).skip(skip).limit(batch_size)
            records = list(cursor)
            
            logging.info(f"Retrieved {len(records)} untranslated records from {collection_name}")
            return records
            
        except Exception as e:
            logging.error(f"Error getting untranslated batch from {collection_name}: {str(e)}")
            return []
    
    def store_hindi_batch(self, collection_name: str, hindi_records: List[Dict]) -> int:
        """Store Hindi translations in batch"""
        if not hindi_records:
            return 0
            
        try:
            hindi_collection_name = f"{collection_name}_hindi"
            hindi_collection = self.db[hindi_collection_name]
            
            # Prepare documents
            documents = []
            for record in hindi_records:
                document = {
                    "question": record.get('question', ''),
                    "options": record.get('options', []),
                    "answer": record.get('answer', ''),
                    "explanation": record.get('explanation', ''),
                    "grade": record.get('grade', 'Clerical Tier I'),
                    "exam_name": record.get('exam_name', 'Clerk'),
                    "exam_category": record.get('exam_category', ''),
                    "exam_sub_category": record.get('exam_sub_category', ''),
                    "svg_code": record.get('svg_code', ''),
                    "svg_explanation": record.get('svg_explanation', ''),
                    "options_svg": record.get('options_svg'),
                    "question_hash": record.get('question_hash', ''),
                    "exam_type": record.get('exam_type', ''),
                    "tier": record.get('tier', ''),
                    "source_id": record.get('source_id'),
                    "language": "hindi",
                    "created_at": datetime.now(timezone.utc),
                    "translated_at": datetime.now(timezone.utc)
                }
                documents.append(document)
            
            # Batch insert
            result = hindi_collection.insert_many(documents)
            inserted_count = len(result.inserted_ids) if result.inserted_ids else 0
            
            logging.info(f"Stored {inserted_count} Hindi records in {hindi_collection_name}")
            return inserted_count
            
        except Exception as e:
            logging.error(f"Error storing Hindi batch for {collection_name}: {str(e)}")
            return 0

class ParallelHindiTranslationService:
    """Main service for parallel Hindi translation"""
    
    def __init__(self):
        self.setup_logging()
        self.stats = ProcessingStats()
        self.rate_limiter = RateLimiter(base_delay=RATE_LIMIT_DELAY)
        self.processor = CollectionProcessor(MONGODB_URI, MONGODB_DATABASE)
        self.task_queue = Queue()
        self.result_queue = Queue()
        self.shutdown_event = threading.Event()
        
        # Log API configuration
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Using API Provider: {API_PROVIDER}")
        if API_PROVIDER == "claude":
            self.logger.info(f"Claude Model: {MODEL_NAME}")
            self.logger.info(f"Claude Base URL: {CLAUDE_BASE_URL}")
        else:
            self.logger.info(f"GPT-OSS URL: {GPT_OSS_URL}")
            self.logger.info(f"GPT-OSS Model: {MODEL_NAME}")
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        # Health check server
        self.app = FastAPI(title="Hindi Translation Service", version="1.0.0")
        self.setup_health_endpoints()
    
    def setup_logging(self):
        """Setup comprehensive logging"""
        Path("logs").mkdir(exist_ok=True)
        
        log_format = '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
        logging.basicConfig(
            level=logging.INFO,
            format=log_format,
            handlers=[
                logging.FileHandler(f"logs/parallel_hindi_translation_{WORKER_ID}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Parallel Hindi Translation Service started - Worker: {WORKER_ID}")
        self.logger.info(f"Assigned collections for {WORKER_ID}: {COLLECTIONS_TO_PROCESS}")
    
    def setup_health_endpoints(self):
        """Setup health check endpoints"""
        
        @self.app.get("/health")
        async def health_check():
            """Health check endpoint"""
            try:
                # Check MongoDB connection
                self.processor.client.server_info()
                
                # Get system stats
                memory_usage = psutil.virtual_memory().percent
                cpu_usage = psutil.cpu_percent()
                
                return {
                    "status": "healthy",
                    "worker_id": WORKER_ID,
                    "timestamp": datetime.now().isoformat(),
                    "system": {
                        "memory_usage_percent": memory_usage,
                        "cpu_usage_percent": cpu_usage
                    },
                    "stats": asdict(self.stats)
                }
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"Service unhealthy: {str(e)}")
        
        @self.app.get("/status")
        async def get_status():
            """Get detailed processing status"""
            return {
                "worker_id": WORKER_ID,
                "stats": asdict(self.stats),
                "collections_status": [
                    self.processor.get_collection_status(collection)
                    for collection in COLLECTIONS_TO_PROCESS
                ],
                "timestamp": datetime.now().isoformat()
            }
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        self.logger.info("Received shutdown signal, initiating graceful shutdown...")
        self.shutdown_event.set()
    
    async def process_collection_batch(self, collection_name: str, batch_records: List[Dict]) -> Dict:
        """Process a single batch for a collection"""
        batch_id = f"{collection_name}_{int(time.time())}"
        self.logger.info(f"Processing batch {batch_id} with {len(batch_records)} records")
        
        try:
            async with HindiTranslatorAsync(self.rate_limiter) as translator:
                # Translate records
                hindi_records = await translator.translate_records_to_hindi(batch_records)
                
                if hindi_records:
                    # Store translated records
                    stored_count = self.processor.store_hindi_batch(collection_name, hindi_records)
                    
                    # Update stats
                    self.stats.total_records_processed += len(batch_records)
                    self.stats.total_records_translated += len(hindi_records)
                    self.stats.total_records_stored += stored_count
                    
                    self.logger.info(f"Batch {batch_id} completed: {len(hindi_records)} translated, {stored_count} stored")
                    
                    return {
                        "batch_id": batch_id,
                        "collection": collection_name,
                        "status": "success",
                        "processed": len(batch_records),
                        "translated": len(hindi_records),
                        "stored": stored_count
                    }
                else:
                    self.logger.warning(f"No translations returned for batch {batch_id}")
                    return {
                        "batch_id": batch_id,
                        "collection": collection_name,
                        "status": "no_translations",
                        "processed": len(batch_records),
                        "translated": 0,
                        "stored": 0
                    }
                    
        except Exception as e:
            error_msg = f"Error processing batch {batch_id}: {str(e)}"
            self.logger.error(error_msg)
            self.stats.errors.append({
                "batch_id": batch_id,
                "collection": collection_name,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            })
            
            return {
                "batch_id": batch_id,
                "collection": collection_name,
                "status": "failed",
                "error": str(e),
                "processed": len(batch_records),
                "translated": 0,
                "stored": 0
            }
    
    async def process_collection(self, collection_name: str) -> Dict:
        """Process entire collection"""
        self.logger.info(f"Starting processing for collection: {collection_name}")
        start_time = time.time()
        
        try:
            # Get collection status
            status = self.processor.get_collection_status(collection_name)
            
            if status.get("error"):
                return {
                    "collection": collection_name,
                    "status": "failed",
                    "error": status["error"],
                    "processing_time": time.time() - start_time
                }
            
            remaining = status["remaining"]
            if remaining == 0:
                self.logger.info(f"Collection {collection_name} already fully translated")
                return {
                    "collection": collection_name,
                    "status": "already_complete",
                    "total_english": status["total_english"],
                    "total_hindi": status["total_hindi"],
                    "processing_time": time.time() - start_time
                }
            
            self.logger.info(f"Collection {collection_name}: {remaining} records remaining to translate")
            
            # Process in batches
            batch_results = []
            skip = 0
            
            while not self.shutdown_event.is_set():
                # Get next batch
                batch_records = self.processor.get_untranslated_batch(
                    collection_name, BATCH_SIZE, skip
                )
                
                if not batch_records:
                    break
                
                # Process batch
                result = await self.process_collection_batch(collection_name, batch_records)
                batch_results.append(result)
                
                # Update skip for next batch
                skip += BATCH_SIZE
                
                # Small delay between batches
                await asyncio.sleep(1)
            
            processing_time = time.time() - start_time
            
            # Calculate totals
            total_processed = sum(r.get("processed", 0) for r in batch_results)
            total_translated = sum(r.get("translated", 0) for r in batch_results)
            total_stored = sum(r.get("stored", 0) for r in batch_results)
            
            return {
                "collection": collection_name,
                "status": "completed" if not self.shutdown_event.is_set() else "interrupted",
                "total_processed": total_processed,
                "total_translated": total_translated,
                "total_stored": total_stored,
                "batch_results": batch_results,
                "processing_time": processing_time
            }
            
        except Exception as e:
            processing_time = time.time() - start_time
            error_msg = f"Error processing collection {collection_name}: {str(e)}"
            self.logger.error(error_msg)
            
            return {
                "collection": collection_name,
                "status": "failed",
                "error": str(e),
                "processing_time": processing_time
            }
    
    async def run_parallel_processing(self):
        """Run parallel processing for all collections"""
        self.logger.info("Starting parallel processing for all collections")
        
        # Connect to database
        self.processor.connect()
        
        try:
            # Filter collections that need processing
            collections_to_process = []
            for collection_name in COLLECTIONS_TO_PROCESS:
                # Skip Hindi collections (they are targets, not sources)
                if collection_name.endswith("_hindi"):
                    continue
                    
                status = self.processor.get_collection_status(collection_name)
                if status["remaining"] > 0:
                    collections_to_process.append(collection_name)
                    self.logger.info(f"Collection {collection_name}: {status['remaining']} records to translate")
                else:
                    self.logger.info(f"Collection {collection_name}: already complete")
            
            if not collections_to_process:
                self.logger.info("All collections are already fully translated")
                return
            
            self.stats.total_collections = len(collections_to_process)
            
            # Process collections sequentially for this worker (each worker handles different collections)
            results = []
            
            for collection_name in collections_to_process:
                self.logger.info(f"Worker {WORKER_ID} processing collection: {collection_name}")
                
                try:
                    result = await self.process_collection(collection_name)
                    results.append(result)
                except Exception as e:
                    self.logger.error(f"Error processing collection {collection_name}: {str(e)}")
                    results.append({
                        "collection": collection_name,
                        "status": "failed",
                        "error": str(e)
                    })
                
                # Small delay between collections
                await asyncio.sleep(1)
            
            # Process results
            for i, result in enumerate(results):
                collection_name = collections_to_process[i]
                
                if isinstance(result, Exception):
                    self.logger.error(f"Exception processing {collection_name}: {str(result)}")
                    self.stats.errors.append({
                        "collection": collection_name,
                        "error": str(result),
                        "timestamp": datetime.now().isoformat()
                    })
                else:
                    if result.get("status") in ["completed", "already_complete"]:
                        self.stats.completed_collections += 1
                    
                    self.logger.info(f"Collection {collection_name} result: {result.get('status', 'unknown')}")
            
            # Final summary
            total_time = time.time() - self.stats.start_time.timestamp()
            self.logger.info("=== PARALLEL PROCESSING COMPLETE ===")
            self.logger.info(f"Total time: {total_time:.2f}s")
            self.logger.info(f"Collections processed: {self.stats.completed_collections}/{self.stats.total_collections}")
            self.logger.info(f"Total records processed: {self.stats.total_records_processed}")
            self.logger.info(f"Total records translated: {self.stats.total_records_translated}")
            self.logger.info(f"Total records stored: {self.stats.total_records_stored}")
            self.logger.info(f"Errors: {len(self.stats.errors)}")
            
        finally:
            self.processor.disconnect()
    
    def run_health_server(self):
        """Run health check server in background"""
        def start_server():
            uvicorn.run(self.app, host="0.0.0.0", port=8080, log_level="warning")
        
        import threading
        server_thread = threading.Thread(target=start_server, daemon=True)
        server_thread.start()
        self.logger.info("Health check server started on port 8080")

async def main():
    """Main entry point"""
    service = ParallelHindiTranslationService()
    
    # Start health check server
    service.run_health_server()
    
    # Wait a bit for server to start
    await asyncio.sleep(2)
    
    try:
        # Run parallel processing
        await service.run_parallel_processing()
        
    except KeyboardInterrupt:
        service.logger.info("Processing interrupted by user")
    except Exception as e:
        service.logger.error(f"Error during processing: {str(e)}")
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
