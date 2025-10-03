import os
import sys
import json
import logging
import time
import argparse
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import signal
import traceback
from dataclasses import dataclass, asdict
import requests
from anthropic import Anthropic
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ServerSelectionTimeoutError
import pymongo
from dotenv import load_dotenv

load_dotenv()

# Claude API Configuration
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY", "")
CLAUDE_BASE_URL = os.getenv("CLAUDE_BASE_URL", "https://api.anthropic.com")
MODEL_NAME = os.getenv("MODEL_NAME", "claude-3-5-sonnet-20241022")

# Processing Configuration
MAX_TOKENS = int(os.getenv("MAX_TOKENS", 4096))
TEMPERATURE = float(os.getenv("TEMPERATURE", 0.2))  # Lower temperature for translation
MAX_RETRIES = int(os.getenv("MAX_RETRIES", 3))
RETRY_DELAY = int(os.getenv("RETRY_DELAY", 5))

# MongoDB Configuration
MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "")
MONGODB_COLLECTION = os.getenv("MONGO_COLLECTION_NAME", "")

# Logging Configuration
LOG_FILE = "hindi_translation.log"
LOG_LEVEL = "INFO"

class HindiTranslator:
    """Hindi translation service for questions"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = Anthropic(api_key=api_key, base_url=CLAUDE_BASE_URL)
        self.model = MODEL_NAME
        self.max_tokens = MAX_TOKENS
        self.temperature = TEMPERATURE
        
    def _chunk(self, items: List[Dict], size: int = 20) -> List[List[Dict]]:
        """Utility: chunk a list into smaller lists"""
        return [items[i:i+size] for i in range(0, len(items), size)]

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
(If a category isn’t listed, translate literally and concisely.)

VALIDATION PER ITEM
- Ensure `answer` still corresponds to the same option/value as in source.
- If a field is missing in input, pass it through as is.

OUTPUT FORMAT
- Return only the JSON array. No prose, no markdown.

INPUT ARRAY:
{input_array}
"""
        return prompt

    def translate_records_to_hindi(self, records: List[Dict]) -> List[Dict]:
        """Translate a list of English question records to Hindi using GPT-OSS.
        Records are processed in safe-size chunks; returns concatenated Hindi array.
        """
        if not records:
            return []

        all_translated: List[Dict] = []
        for chunk in self._chunk(records, size=20):
            prompt = self._create_hindi_batch_prompt(chunk)

            try:
                logging.info("Requesting Hindi translation for %d records", len(chunk))
                
                # Use Claude API
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                    messages=[
                        {"role": "user", "content": prompt}
                    ]
                )
                
                content = response.content[0].text
                translated = self._extract_json_from_response(content)
                if not isinstance(translated, list):
                    logging.error("Translation chunk did not return a list; skipping chunk")
                    translated = []
                all_translated.extend(translated)
            except Exception as e:
                logging.error(f"Hindi translation error: {str(e)}")
                continue

        return all_translated
    
    def _extract_json_from_response(self, content: str) -> List[Dict]:
        """Extract and parse JSON from AI response with improved error handling"""
        try:
            # Clean the content first
            content = content.strip()
            
            # Find JSON array in the response
            start_idx = content.find('[')
            if start_idx == -1:
                logging.error("No JSON array found in response")
                return []
            
            # Find the matching closing bracket for the array
            bracket_count = 0
            end_idx = start_idx
            for i in range(start_idx, len(content)):
                if content[i] == '[':
                    bracket_count += 1
                elif content[i] == ']':
                    bracket_count -= 1
                    if bracket_count == 0:
                        end_idx = i + 1
                        break
            
            if bracket_count != 0:
                logging.error("Unmatched brackets in JSON response")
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
                logging.error(f"Extracted JSON string: {json_str[:500]}...")
                return []
                
        except Exception as e:
            logging.error(f"Error extracting JSON: {str(e)}")
            return []


class QuestionDatabase:
    """MongoDB database for reading and storing questions"""
    
    def __init__(self, uri: str = None, database_name: str = None, collection_name: str = None):
        self.uri = uri or MONGODB_URI
        self.database_name = database_name or MONGODB_DATABASE
        self.base_collection_name = collection_name or MONGODB_COLLECTION
        self.english_collection_name = self.base_collection_name
        self.hindi_collection_name = f"{self.base_collection_name}_hindi"
        self.client = None
        self.db = None
        self.english_collection = None
        self.hindi_collection = None
        self._initialize_database()
    
    def _initialize_database(self):
        """Initialize MongoDB connection"""
        try:
            # Connect to MongoDB
            self.client = MongoClient(self.uri, serverSelectionTimeoutMS=5000)
            
            # Test connection
            self.client.server_info()
            
            # Get database and collections
            self.db = self.client[self.database_name]
            self.english_collection = self.db[self.english_collection_name]
            self.hindi_collection = self.db[self.hindi_collection_name]
            
            logging.info(f"MongoDB initialized:")
            logging.info(f"  English collection: {self.uri}/{self.database_name}/{self.english_collection_name}")
            logging.info(f"  Hindi collection: {self.uri}/{self.database_name}/{self.hindi_collection_name}")
            
        except ServerSelectionTimeoutError:
            logging.error(f"Could not connect to MongoDB at {self.uri}")
            raise
        except Exception as e:
            logging.error(f"Error initializing MongoDB: {str(e)}")
            raise
    
    def get_english_questions(self, limit: int = None, skip: int = 0, 
                            subject_filter: str = None) -> List[Dict]:
        """Fetch English questions from database (excludes questions that already have Hindi translations)"""
        try:
            # Build query filter - exclude questions that already have Hindi translations
            query = {}
            
            # Filter by subject if specified
            if subject_filter:
                query["exam_sub_category"] = subject_filter
            
            # Get IDs of questions that already have Hindi translations
            hindi_source_ids = set()
            try:
                hindi_questions = self.hindi_collection.find({}, {"source_id": 1})
                hindi_source_ids = {str(q.get("source_id")) for q in hindi_questions if q.get("source_id")}
                logging.info(f"Found {len(hindi_source_ids)} questions already translated to Hindi")
            except Exception as e:
                logging.warning(f"Could not check existing Hindi translations: {str(e)}")
            
            # Build cursor for English questions
            cursor = self.english_collection.find(query)
            
            # Apply skip and limit
            if skip > 0:
                cursor = cursor.skip(skip)
            if limit:
                cursor = cursor.limit(limit)
            
            # Convert to list and filter out already translated questions
            all_questions = list(cursor)
            questions = []
            
            for q in all_questions:
                question_id = str(q.get("_id", ""))
                if question_id not in hindi_source_ids:
                    questions.append(q)
            
            logging.info(f"Retrieved {len(questions)} English questions from database (filtered out {len(all_questions) - len(questions)} already translated)")
            return questions
            
        except Exception as e:
            logging.error(f"Error fetching English questions: {str(e)}")
            return []
    
    def insert_hindi_question(self, question: Dict) -> Optional[str]:
        """Insert a single Hindi question into the Hindi collection"""
        try:
            # Prepare document
            document = {
                "question": question.get('question', ''),
                "options": question.get('options', []),
                "answer": question.get('answer', ''),
                "explanation": question.get('explanation', ''),
                "grade": question.get('grade', 'Clerical Tier I'),
                "exam_name": question.get('exam_name', 'Clerk'),
                "exam_category": question.get('exam_category', ''),
                "exam_sub_category": question.get('exam_sub_category', ''),
                "svg_code": question.get('svg_code', ''),
                "svg_explanation": question.get('svg_explanation', ''),
                "options_svg": question.get('options_svg'),
                "question_hash": question.get('question_hash', ''),
                "exam_type": question.get('exam_type', ''),
                "tier": question.get('tier', ''),
                "source_id": question.get('source_id'),  # Reference to original English question
                "language": "hindi",  # Mark as Hindi question
                "created_at": datetime.now(timezone.utc),
                "translated_at": datetime.now(timezone.utc)
            }
            
            # Insert document into Hindi collection
            result = self.hindi_collection.insert_one(document)
            
            if result.inserted_id:
                logging.debug(f"Hindi question inserted with ID: {result.inserted_id}")
                return str(result.inserted_id)
            else:
                logging.error("Failed to insert Hindi question")
                return None
                
        except Exception as e:
            logging.error(f"Error inserting Hindi question: {str(e)}")
            return None
    
    def insert_hindi_questions_batch(self, questions: List[Dict]) -> int:
        """Insert multiple Hindi questions in a batch for better performance"""
        if not questions:
            return 0
            
        try:
            # Prepare documents
            documents = []
            for question in questions:
                document = {
                    "question": question.get('question', ''),
                    "options": question.get('options', []),
                    "answer": question.get('answer', ''),
                    "explanation": question.get('explanation', ''),
                    "grade": question.get('grade', 'Clerical Tier I'),
                    "exam_name": question.get('exam_name', 'Clerk'),
                    "exam_category": question.get('exam_category', ''),
                    "exam_sub_category": question.get('exam_sub_category', ''),
                    "svg_code": question.get('svg_code', ''),
                    "svg_explanation": question.get('svg_explanation', ''),
                    "options_svg": question.get('options_svg'),
                    "question_hash": question.get('question_hash', ''),
                    "exam_type": question.get('exam_type', ''),
                    "tier": question.get('tier', ''),
                    "source_id": question.get('source_id'),  # Reference to original English question
                    "language": "hindi",  # Mark as Hindi question
                    "created_at": datetime.now(timezone.utc),
                    "translated_at": datetime.now(timezone.utc)
                }
                documents.append(document)
            
            # Batch insert into Hindi collection
            result = self.hindi_collection.insert_many(documents)
            
            inserted_count = len(result.inserted_ids) if result.inserted_ids else 0
            logging.info(f"Batch inserted {inserted_count} Hindi questions")
            return inserted_count
                
        except Exception as e:
            logging.error(f"Error batch inserting Hindi questions: {str(e)}")
            return 0
    
    def get_subjects_list(self) -> List[str]:
        """Get list of unique subjects from English collection"""
        try:
            subjects = self.english_collection.distinct("exam_sub_category")
            logging.info(f"Found {len(subjects)} unique subjects in English collection")
            return subjects
        except Exception as e:
            logging.error(f"Error fetching subjects list: {str(e)}")
            return []
    
    def count_questions(self, subject_filter: str = None, language: str = None) -> int:
        """Count questions in appropriate collection based on language"""
        try:
            query = {}
            if subject_filter:
                query["exam_sub_category"] = subject_filter
            
            # Choose collection based on language
            if language == "hindi":
                collection = self.hindi_collection
            else:
                collection = self.english_collection
                
            count = collection.count_documents(query)
            return count
        except Exception as e:
            logging.error(f"Error counting questions: {str(e)}")
            return 0
    
    def close(self):
        """Close database connection"""
        if self.client:
            self.client.close()
            logging.info("MongoDB connection closed")


class HindiTranslationService:
    """Main service for translating questions to Hindi"""
    
    def __init__(self, api_key: str, mongodb_uri: str = None, database_name: str = None, collection_name: str = None):
        self.logger = self._setup_logging()
        self.api_key = api_key
        
        # Initialize components
        self.translator = HindiTranslator(api_key)
        self.database = QuestionDatabase(mongodb_uri, database_name, collection_name)
        
        # Statistics tracking
        self.stats = {
            'total_fetched': 0,
            'total_translated': 0,
            'total_stored': 0,
            'errors': [],
            'processing_times': [],
            'subjects_processed': []
        }
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _setup_logging(self) -> logging.Logger:
        """Setup comprehensive logging"""
        # Create logs directory
        Path("logs").mkdir(exist_ok=True)
        
        # Configure logging
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        logging.basicConfig(
            level=logging.INFO,
            format=log_format,
            handlers=[
                logging.FileHandler(f"logs/hindi_translation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        return logging.getLogger(__name__)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        self.logger.info("Received shutdown signal, saving progress...")
        self._save_progress()
        if self.database:
            self.database.close()
        sys.exit(0)
    
    def translate_subject(self, subject_name: str, batch_size: int = 50) -> Dict:
        """Translate all questions for a specific subject"""
        self.logger.info(f"Starting translation for subject: {subject_name}")
        start_time = time.time()
        
        try:
            # Get English questions for this subject
            english_questions = self.database.get_english_questions(subject_filter=subject_name)
            
            if not english_questions:
                self.logger.warning(f"No English questions found for subject: {subject_name}")
                return {
                    'subject': subject_name,
                    'status': 'no_data',
                    'fetched': 0,
                    'translated': 0,
                    'stored': 0,
                    'processing_time': time.time() - start_time
                }
            
            self.logger.info(f"Found {len(english_questions)} English questions for {subject_name}")
            
            # Process in batches
            total_translated = 0
            total_stored = 0
            
            for i in range(0, len(english_questions), batch_size):
                batch = english_questions[i:i + batch_size]
                self.logger.info(f"Processing batch {i//batch_size + 1}/{(len(english_questions) + batch_size - 1)//batch_size}")
                
                # Translate batch
                hindi_questions = self.translator.translate_records_to_hindi(batch)
                
                if hindi_questions:
                    total_translated += len(hindi_questions)
                    
                    # Store Hindi questions using batch insertion for better performance
                    stored_count = self.database.insert_hindi_questions_batch(hindi_questions)
                    
                    total_stored += stored_count
                    self.logger.info(f"Batch processed: {len(hindi_questions)} translated, {stored_count} stored")
                
                # Small delay between batches
                time.sleep(1)
            
            processing_time = time.time() - start_time
            
            # Update statistics
            self.stats['total_fetched'] += len(english_questions)
            self.stats['total_translated'] += total_translated
            self.stats['total_stored'] += total_stored
            self.stats['subjects_processed'].append(subject_name)
            self.stats['processing_times'].append(processing_time)
            
            result = {
                'subject': subject_name,
                'status': 'success',
                'fetched': len(english_questions),
                'translated': total_translated,
                'stored': total_stored,
                'processing_time': processing_time
            }
            
            self.logger.info(f"Completed translation for {subject_name}: {result}")
            return result
            
        except Exception as e:
            processing_time = time.time() - start_time
            error_msg = f"Error translating {subject_name}: {str(e)}"
            self.logger.error(error_msg)
            
            self.stats['errors'].append({
                'subject': subject_name,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            })
            
            return {
                'subject': subject_name,
                'status': 'failed',
                'error': str(e),
                'processing_time': processing_time
            }
    
    def translate_all_subjects(self, batch_size: int = 50) -> Dict:
        """Translate questions for all subjects"""
        self.logger.info("Starting translation for all subjects")
        start_time = time.time()
        
        # Get list of subjects
        subjects = self.database.get_subjects_list()
        
        if not subjects:
            self.logger.error("No subjects found in database")
            return {
                'status': 'failed',
                'error': 'No subjects found in database',
                'total_time': time.time() - start_time
            }
        
        self.logger.info(f"Found {len(subjects)} subjects to translate")
        
        results = []
        for i, subject in enumerate(subjects, 1):
            self.logger.info(f"Processing subject {i}/{len(subjects)}: {subject}")
            
            result = self.translate_subject(subject, batch_size)
            results.append(result)
            
            # Progress update
            progress = (i / len(subjects)) * 100
            self.logger.info(f"Progress: {progress:.1f}% ({i}/{len(subjects)})")
            
            # Small delay between subjects
            if i < len(subjects):
                time.sleep(2)
        
        total_time = time.time() - start_time
        
        # Final summary
        summary = {
            'total_subjects': len(subjects),
            'total_time': total_time,
            'results': results,
            'statistics': self.stats,
            'timestamp': datetime.now().isoformat()
        }
        
        self.logger.info("=== TRANSLATION COMPLETE ===")
        self.logger.info(f"Total time: {total_time:.2f}s")
        self.logger.info(f"Total fetched: {self.stats['total_fetched']}")
        self.logger.info(f"Total translated: {self.stats['total_translated']}")
        self.logger.info(f"Total stored: {self.stats['total_stored']}")
        self.logger.info(f"Success rate: {(self.stats['total_stored']/self.stats['total_fetched']*100):.1f}%" if self.stats['total_fetched'] > 0 else "0%")
        
        return summary
    
    def save_translations_to_file(self, subject_name: str = None, output_dir: str = "hindi_translations"):
        """Save Hindi translations to JSON files"""
        Path(output_dir).mkdir(exist_ok=True)
        
        # Build query for Hindi questions
        query = {}
        if subject_name:
            query["exam_sub_category"] = subject_name
        
        # Fetch Hindi questions from Hindi collection
        hindi_questions = list(self.database.hindi_collection.find(query))
        
        if not hindi_questions:
            self.logger.warning("No Hindi questions found to save")
            return
        
        # Convert ObjectId to string for JSON serialization
        for question in hindi_questions:
            if '_id' in question:
                question['_id'] = str(question['_id'])
        
        # Save to file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"hindi_questions_{subject_name or 'all'}_{timestamp}.json"
        filepath = Path(output_dir) / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(hindi_questions, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Saved {len(hindi_questions)} Hindi questions to {filepath}")
    
    def _save_progress(self):
        """Save current progress to file"""
        progress_file = f"progress_hindi_translation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(progress_file, 'w', encoding='utf-8') as f:
            json.dump({
                'statistics': self.stats,
                'timestamp': datetime.now().isoformat()
            }, f, indent=2, ensure_ascii=False)
        self.logger.info(f"Progress saved to {progress_file}")
    
    def get_translation_status(self) -> Dict:
        """Get current translation status"""
        try:
            total_english = self.database.count_questions()
            total_hindi = self.database.count_questions(language="hindi")
            
            subjects = self.database.get_subjects_list()
            subject_status = []
            
            for subject in subjects:
                english_count = self.database.count_questions(subject_filter=subject)
                hindi_count = self.database.count_questions(subject_filter=subject, language="hindi")
                
                subject_status.append({
                    'subject': subject,
                    'english_questions': english_count,
                    'hindi_questions': hindi_count,
                    'translation_percentage': (hindi_count / english_count * 100) if english_count > 0 else 0
                })
            
            return {
                'english_collection': self.database.english_collection_name,
                'hindi_collection': self.database.hindi_collection_name,
                'total_english_questions': total_english,
                'total_hindi_questions': total_hindi,
                'overall_translation_percentage': (total_hindi / total_english * 100) if total_english > 0 else 0,
                'subjects': subject_status,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error getting translation status: {str(e)}")
            return {'error': str(e)}
    
    def close(self):
        """Clean up resources"""
        if self.database:
            self.database.close()
        self.logger.info("Hindi Translation Service closed")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Hindi Translation Service for Questions')
    parser.add_argument('--api-key', help='Claude API Key (or set CLAUDE_API_KEY env var)')
    parser.add_argument('--mongodb-uri', help='MongoDB connection URI (or set MONGODB_URI env var)')
    parser.add_argument('--database', help='MongoDB database name (or set MONGODB_DATABASE env var)')
    parser.add_argument('--collection', help='MongoDB collection name (or set MONGO_COLLECTION_NAME env var)')
    parser.add_argument('--subject', help='Specific subject to translate (default: all subjects)')
    parser.add_argument('--batch-size', type=int, default=50, help='Batch size for processing (default: 50)')
    parser.add_argument('--status', action='store_true', help='Show translation status and exit')
    parser.add_argument('--export', action='store_true', help='Export Hindi translations to JSON files')
    parser.add_argument('--output-dir', default='hindi_translations', help='Output directory for exported files')
    
    args = parser.parse_args()
    
    # Get API Key
    api_key = args.api_key or os.getenv("CLAUDE_API_KEY", "") 
    if not api_key:
        print("Error: Claude API Key is required. Set CLAUDE_API_KEY environment variable or use --api-key")
        sys.exit(1)
    
    # Initialize service
    service = HindiTranslationService(
        api_key=api_key,
        mongodb_uri=args.mongodb_uri,
        database_name=args.database,
        collection_name=args.collection
    )
    
    try:
        # Handle status check
        if args.status:
            print("Getting translation status...")
            status = service.get_translation_status()
            print(f"\nCollection Information:")
            print(f"English Collection: {status.get('english_collection', 'N/A')}")
            print(f"Hindi Collection: {status.get('hindi_collection', 'N/A')}")
            print(f"\nTranslation Status:")
            print(f"Total English Questions: {status.get('total_english_questions', 0)}")
            print(f"Total Hindi Questions: {status.get('total_hindi_questions', 0)}")
            print(f"Overall Translation: {status.get('overall_translation_percentage', 0):.1f}%")
            print(f"\nSubject-wise Status:")
            for subject_info in status.get('subjects', []):
                print(f"  {subject_info['subject']}: {subject_info['hindi_questions']}/{subject_info['english_questions']} ({subject_info['translation_percentage']:.1f}%)")
            return
        
        # Handle export
        if args.export:
            print(f"Exporting Hindi translations to {args.output_dir}...")
            service.save_translations_to_file(args.subject, args.output_dir)
            print("Export completed!")
            return
        
        # Run translation
        if args.subject:
            print(f"Translating questions for subject: {args.subject}")
            result = service.translate_subject(args.subject, args.batch_size)
            
            # Save result
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            result_file = f"hindi_translation_result_{args.subject}_{timestamp}.json"
            with open(result_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            
            print(f"Translation completed for {args.subject}")
            print(f"Result saved to: {result_file}")
        else:
            print("Translating questions for all subjects...")
            results = service.translate_all_subjects(args.batch_size)
            
            # Save results
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            results_file = f"hindi_translation_results_{timestamp}.json"
            with open(results_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            
            print(f"Translation completed for all subjects")
            print(f"Results saved to: {results_file}")
        
    except KeyboardInterrupt:
        print("\nTranslation interrupted by user")
    except Exception as e:
        print(f"Error during translation: {str(e)}")
        traceback.print_exc()
    finally:
        service.close()


if __name__ == "__main__":
    main()
