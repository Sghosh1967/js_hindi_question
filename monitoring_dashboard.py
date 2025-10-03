#!/usr/bin/env python3
"""
Monitoring Dashboard for Hindi Translation Service
Provides real-time monitoring and statistics
"""

import os
import sys
import json
import time
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
import logging

import requests
from pymongo import MongoClient
from dotenv import load_dotenv
import psutil

load_dotenv()

# Configuration
MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "")
HEALTH_CHECK_URL = "http://localhost:8080"
REFRESH_INTERVAL = 30  # seconds

class TranslationMonitor:
    """Monitor for Hindi translation service"""
    
    def __init__(self):
        self.mongodb_uri = MONGODB_URI
        self.database_name = MONGODB_DATABASE
        self.client = None
        self.db = None
        self.collections = [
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
        
    def connect_mongodb(self):
        """Connect to MongoDB"""
        try:
            self.client = MongoClient(self.mongodb_uri, serverSelectionTimeoutMS=5000)
            self.client.server_info()  # Test connection
            self.db = self.client[self.database_name]
            return True
        except Exception as e:
            print(f"Failed to connect to MongoDB: {str(e)}")
            return False
    
    def get_collection_stats(self) -> List[Dict]:
        """Get statistics for all collections"""
        stats = []
        
        for collection_name in self.collections:
            try:
                english_collection = self.db[collection_name]
                hindi_collection_name = f"{collection_name}_hindi"
                hindi_collection = self.db[hindi_collection_name]
                
                # Count documents
                total_english = english_collection.count_documents({})
                total_hindi = hindi_collection.count_documents({})
                
                # Get translated source IDs
                translated_ids = set()
                try:
                    hindi_docs = hindi_collection.find({}, {"source_id": 1})
                    translated_ids = {str(doc.get("source_id")) for doc in hindi_docs if doc.get("source_id")}
                except Exception:
                    pass
                
                completion_percentage = (len(translated_ids) / total_english * 100) if total_english > 0 else 0
                
                stats.append({
                    "collection": collection_name,
                    "english_count": total_english,
                    "hindi_count": total_hindi,
                    "translated_count": len(translated_ids),
                    "remaining": total_english - len(translated_ids),
                    "completion_percentage": completion_percentage,
                    "status": "complete" if completion_percentage >= 100 else "in_progress" if completion_percentage > 0 else "pending"
                })
                
            except Exception as e:
                stats.append({
                    "collection": collection_name,
                    "error": str(e),
                    "status": "error"
                })
        
        return stats
    
    def get_service_health(self) -> Dict:
        """Get service health from health endpoint"""
        try:
            response = requests.get(f"{HEALTH_CHECK_URL}/health", timeout=5)
            if response.status_code == 200:
                return response.json()
            else:
                return {"status": "unhealthy", "error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"status": "unreachable", "error": str(e)}
    
    def get_service_status(self) -> Dict:
        """Get detailed service status"""
        try:
            response = requests.get(f"{HEALTH_CHECK_URL}/status", timeout=5)
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}
    
    def get_system_stats(self) -> Dict:
        """Get system resource statistics"""
        try:
            return {
                "cpu_percent": psutil.cpu_percent(interval=1),
                "memory": {
                    "total": psutil.virtual_memory().total,
                    "available": psutil.virtual_memory().available,
                    "percent": psutil.virtual_memory().percent,
                    "used": psutil.virtual_memory().used
                },
                "disk": {
                    "total": psutil.disk_usage('/').total,
                    "used": psutil.disk_usage('/').used,
                    "free": psutil.disk_usage('/').free,
                    "percent": psutil.disk_usage('/').percent
                }
            }
        except Exception as e:
            return {"error": str(e)}
    
    def format_bytes(self, bytes_value: int) -> str:
        """Format bytes to human readable format"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes_value < 1024.0:
                return f"{bytes_value:.1f} {unit}"
            bytes_value /= 1024.0
        return f"{bytes_value:.1f} PB"
    
    def print_dashboard(self):
        """Print monitoring dashboard"""
        # Clear screen
        os.system('clear' if os.name == 'posix' else 'cls')
        
        print("=" * 80)
        print("🇮🇳 HINDI TRANSLATION SERVICE MONITORING DASHBOARD")
        print("=" * 80)
        print(f"Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print()
        
        # Service Health
        health = self.get_service_health()
        health_status = health.get("status", "unknown")
        health_color = "🟢" if health_status == "healthy" else "🔴" if health_status == "unhealthy" else "🟡"
        
        print(f"🏥 SERVICE HEALTH: {health_color} {health_status.upper()}")
        if health.get("worker_id"):
            print(f"   Worker ID: {health['worker_id']}")
        if health.get("error"):
            print(f"   Error: {health['error']}")
        print()
        
        # System Resources
        system_stats = self.get_system_stats()
        if not system_stats.get("error"):
            print("💻 SYSTEM RESOURCES:")
            print(f"   CPU Usage: {system_stats['cpu_percent']:.1f}%")
            print(f"   Memory: {system_stats['memory']['percent']:.1f}% ({self.format_bytes(system_stats['memory']['used'])}/{self.format_bytes(system_stats['memory']['total'])})")
            print(f"   Disk: {system_stats['disk']['percent']:.1f}% ({self.format_bytes(system_stats['disk']['used'])}/{self.format_bytes(system_stats['disk']['total'])})")
        print()
        
        # Service Statistics
        service_status = self.get_service_status()
        if not service_status.get("error") and service_status.get("stats"):
            stats = service_status["stats"]
            print("📊 PROCESSING STATISTICS:")
            print(f"   Total Collections: {stats.get('total_collections', 0)}")
            print(f"   Completed Collections: {stats.get('completed_collections', 0)}")
            print(f"   Records Processed: {stats.get('total_records_processed', 0)}")
            print(f"   Records Translated: {stats.get('total_records_translated', 0)}")
            print(f"   Records Stored: {stats.get('total_records_stored', 0)}")
            print(f"   Errors: {len(stats.get('errors', []))}")
            
            if stats.get('start_time'):
                start_time = datetime.fromisoformat(stats['start_time'].replace('Z', '+00:00'))
                elapsed = datetime.now(timezone.utc) - start_time
                print(f"   Running Time: {str(elapsed).split('.')[0]}")
        print()
        
        # Collection Status
        if self.connect_mongodb():
            collection_stats = self.get_collection_stats()
            
            print("📚 COLLECTION STATUS:")
            print("-" * 80)
            print(f"{'Collection Name':<35} {'English':<8} {'Hindi':<8} {'Progress':<10} {'Status':<12}")
            print("-" * 80)
            
            total_english = 0
            total_hindi = 0
            total_translated = 0
            
            for stat in collection_stats:
                if stat.get("error"):
                    print(f"{stat['collection']:<35} {'ERROR':<8} {'ERROR':<8} {'ERROR':<10} {'ERROR':<12}")
                    continue
                
                collection_name = stat["collection"]
                english_count = stat["english_count"]
                hindi_count = stat["hindi_count"]
                translated_count = stat["translated_count"]
                completion = stat["completion_percentage"]
                status = stat["status"]
                
                # Truncate long collection names
                display_name = collection_name[:32] + "..." if len(collection_name) > 35 else collection_name
                
                # Status emoji
                status_emoji = "✅" if status == "complete" else "🔄" if status == "in_progress" else "⏳"
                
                print(f"{display_name:<35} {english_count:<8} {hindi_count:<8} {completion:>7.1f}% {status_emoji} {status:<10}")
                
                total_english += english_count
                total_hindi += hindi_count
                total_translated += translated_count
            
            print("-" * 80)
            overall_completion = (total_translated / total_english * 100) if total_english > 0 else 0
            print(f"{'TOTAL':<35} {total_english:<8} {total_hindi:<8} {overall_completion:>7.1f}% {'📈':<2} {'OVERALL':<10}")
            print("-" * 80)
            
            # Progress bar
            progress_width = 50
            filled_width = int(progress_width * overall_completion / 100)
            progress_bar = "█" * filled_width + "░" * (progress_width - filled_width)
            print(f"Overall Progress: [{progress_bar}] {overall_completion:.1f}%")
            print()
            
            # Summary
            remaining = total_english - total_translated
            print("📋 SUMMARY:")
            print(f"   Total English Questions: {total_english:,}")
            print(f"   Total Translated: {total_translated:,}")
            print(f"   Remaining: {remaining:,}")
            print(f"   Overall Completion: {overall_completion:.1f}%")
            
            if remaining > 0 and service_status.get("stats", {}).get("total_records_processed", 0) > 0:
                # Estimate completion time
                processed = service_status["stats"]["total_records_processed"]
                if stats.get('start_time'):
                    start_time = datetime.fromisoformat(stats['start_time'].replace('Z', '+00:00'))
                    elapsed_seconds = (datetime.now(timezone.utc) - start_time).total_seconds()
                    if elapsed_seconds > 0:
                        rate = processed / elapsed_seconds
                        if rate > 0:
                            eta_seconds = remaining / rate
                            eta = str(datetime.timedelta(seconds=int(eta_seconds)))
                            print(f"   Estimated Completion: {eta}")
        else:
            print("❌ Could not connect to MongoDB")
        
        print()
        print("=" * 80)
        print("Press Ctrl+C to exit | Refreshes every 30 seconds")
        print("=" * 80)
    
    def run_monitor(self):
        """Run continuous monitoring"""
        try:
            while True:
                self.print_dashboard()
                time.sleep(REFRESH_INTERVAL)
        except KeyboardInterrupt:
            print("\n\n👋 Monitoring stopped by user")
        except Exception as e:
            print(f"\n\n❌ Monitoring error: {str(e)}")
        finally:
            if self.client:
                self.client.close()

def main():
    """Main entry point"""
    if len(sys.argv) > 1 and sys.argv[1] in ["-h", "--help"]:
        print("Hindi Translation Service Monitor")
        print("Usage: python monitoring_dashboard.py")
        print("\nThis tool provides real-time monitoring of the translation service.")
        print("It shows collection progress, service health, and system resources.")
        return
    
    monitor = TranslationMonitor()
    monitor.run_monitor()

if __name__ == "__main__":
    main()
