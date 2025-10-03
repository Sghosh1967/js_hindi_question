#!/bin/bash

# Hindi Translation Service Runner Script
# This script helps you run the translation service with different configurations

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if required environment variables are set
check_env() {
    local required_vars=("GPT_OSS_URL" "MODEL_NAME" "MONGODB_URI" "MONGODB_DATABASE")
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var}" ]]; then
            missing_vars+=("$var")
        fi
    done
    
    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        print_error "Missing required environment variables:"
        for var in "${missing_vars[@]}"; do
            echo "  - $var"
        done
        echo ""
        print_warning "Please set these variables in your .env file or export them directly."
        print_warning "You can copy config.env.example to .env and modify it."
        exit 1
    fi
}

# Function to create necessary directories
setup_directories() {
    print_status "Creating necessary directories..."
    mkdir -p logs
    mkdir -p output
    mkdir -p config
    print_success "Directories created successfully"
}

# Function to show usage
show_usage() {
    echo "Usage: $0 [COMMAND] [OPTIONS]"
    echo ""
    echo "Commands:"
    echo "  start           Start the translation service"
    echo "  docker          Run with Docker Compose"
    echo "  status          Check translation status"
    echo "  health          Check service health"
    echo "  stop            Stop all running services"
    echo "  logs            Show service logs"
    echo "  clean           Clean up logs and output files"
    echo ""
    echo "Options:"
    echo "  --batch-size N     Set batch size (default: 10)"
    echo "  --workers N        Set number of workers (default: 10)"
    echo "  --rate-limit N     Set rate limit delay in seconds (default: 2.0)"
    echo "  --collection NAME  Process specific collection only"
    echo ""
    echo "Examples:"
    echo "  $0 start --batch-size 10 --workers 2"
    echo "  $0 docker"
    echo "  $0 status"
    echo "  $0 health"
}

# Function to start the service locally
start_service() {
    print_status "Starting Hindi Translation Service..."
    
    # Load environment variables
    if [[ -f ".env" ]]; then
        print_status "Loading environment from .env file..."
        export $(cat .env | grep -v '^#' | xargs)
    fi
    
    check_env
    setup_directories
    
    # Set default values for optional parameters
    export BATCH_SIZE=${BATCH_SIZE:-10}
    export MAX_WORKERS=${MAX_WORKERS:-10}
    export RATE_LIMIT_DELAY=${RATE_LIMIT_DELAY:-2.0}
    
    print_status "Configuration:"
    echo "  Batch Size: $BATCH_SIZE"
    echo "  Max Workers: $MAX_WORKERS"
    echo "  Rate Limit Delay: ${RATE_LIMIT_DELAY}s"
    echo "  GPT-OSS URL: $GPT_OSS_URL"
    echo "  MongoDB Database: $MONGODB_DATABASE"
    echo ""
    
    # Start the service
    python parallel_hindi_translator.py
}

# Function to run with Docker
run_docker() {
    print_status "Starting services with Docker Compose..."
    
    if [[ ! -f ".env" ]]; then
        print_warning ".env file not found. Creating from example..."
        cp config.env.example .env
        print_warning "Please edit .env file with your actual configuration before running again."
        exit 1
    fi
    
    setup_directories
    
    # Build and start services
    docker-compose up --build -d
    
    print_success "Services started successfully!"
    print_status "You can check the status with: $0 logs"
    print_status "Health check available at: http://localhost:8080/health"
}

# Function to check status
check_status() {
    print_status "Checking translation status..."
    
    if command -v curl &> /dev/null; then
        curl -s http://localhost:8080/status | python -m json.tool
    else
        print_warning "curl not found. Please install curl or check manually at http://localhost:8080/status"
    fi
}

# Function to check health
check_health() {
    print_status "Checking service health..."
    
    if command -v curl &> /dev/null; then
        response=$(curl -s -w "%{http_code}" http://localhost:8080/health)
        http_code="${response: -3}"
        body="${response%???}"
        
        if [[ "$http_code" == "200" ]]; then
            print_success "Service is healthy!"
            echo "$body" | python -m json.tool
        else
            print_error "Service is unhealthy (HTTP $http_code)"
            echo "$body"
        fi
    else
        print_warning "curl not found. Please install curl or check manually at http://localhost:8080/health"
    fi
}

# Function to stop services
stop_services() {
    print_status "Stopping services..."
    
    # Stop Docker services
    if docker-compose ps -q &> /dev/null; then
        docker-compose down
        print_success "Docker services stopped"
    fi
    
    # Stop local processes
    pkill -f "parallel_hindi_translator.py" || true
    print_success "Local services stopped"
}

# Function to show logs
show_logs() {
    print_status "Showing service logs..."
    
    if docker-compose ps -q &> /dev/null; then
        docker-compose logs -f
    else
        print_status "Docker services not running. Showing local logs..."
        if [[ -d "logs" ]]; then
            tail -f logs/*.log
        else
            print_warning "No log files found"
        fi
    fi
}

# Function to clean up
clean_up() {
    print_status "Cleaning up logs and output files..."
    
    read -p "Are you sure you want to delete all logs and output files? (y/N): " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf logs/*
        rm -rf output/*
        print_success "Cleanup completed"
    else
        print_status "Cleanup cancelled"
    fi
}

# Parse command line arguments
COMMAND=""
BATCH_SIZE=""
MAX_WORKERS=""
RATE_LIMIT_DELAY=""
COLLECTION=""

while [[ $# -gt 0 ]]; do
    case $1 in
        start|docker|status|health|stop|logs|clean)
            COMMAND="$1"
            shift
            ;;
        --batch-size)
            BATCH_SIZE="$2"
            shift 2
            ;;
        --workers)
            MAX_WORKERS="$2"
            shift 2
            ;;
        --rate-limit)
            RATE_LIMIT_DELAY="$2"
            shift 2
            ;;
        --collection)
            COLLECTION="$2"
            shift 2
            ;;
        -h|--help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Export optional parameters if provided
[[ -n "$BATCH_SIZE" ]] && export BATCH_SIZE
[[ -n "$MAX_WORKERS" ]] && export MAX_WORKERS
[[ -n "$RATE_LIMIT_DELAY" ]] && export RATE_LIMIT_DELAY
[[ -n "$COLLECTION" ]] && export TARGET_COLLECTION

# Execute command
case "$COMMAND" in
    start)
        start_service
        ;;
    docker)
        run_docker
        ;;
    status)
        check_status
        ;;
    health)
        check_health
        ;;
    stop)
        stop_services
        ;;
    logs)
        show_logs
        ;;
    clean)
        clean_up
        ;;
    "")
        print_error "No command specified"
        show_usage
        exit 1
        ;;
    *)
        print_error "Unknown command: $COMMAND"
        show_usage
        exit 1
        ;;
esac
