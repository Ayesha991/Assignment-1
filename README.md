# BookAPI: RESTful Service for GoodBooks-10k Collection

This project delivers a comprehensive web service built with FastAPI, providing programmatic access to the GoodBooks-10k literary dataset through a MongoDB-backed REST interface.

## Core Capabilities

### Data Management
* Full create, read, update, and delete operations across all resource types
* Sophisticated query mechanisms supporting text search and multi-field filtering
* Paginated result sets to optimize network traffic and client performance

### User Interaction Features
* Star-based rating submission and modification (1-5 scale)
* Statistical aggregation of user feedback by title
* Tag-based content categorization and discovery
* Personal reading queue management per user account

### Security & Operations
* Header-based API token verification for write operations
* Per-client request throttling at 60 queries per minute
* Structured JSON logging for all incoming requests
* System health monitoring and performance metrics
* Automated API documentation via OpenAPI/Swagger

### Infrastructure
* Containerized deployment using Docker orchestration
* Document-oriented persistence with MongoDB 7.x
* Production-grade ASGI server implementation

## Available Routes

**Book Resources**
- `GET /books` → Query and browse book catalog (supports filters, sorting, pagination)
- `GET /books/{book_id}` → Retrieve individual book record
- `GET /books/{book_id}/tags` → Fetch associated category tags
- `GET /books/{book_id}/ratings/summary` → Statistical rating breakdown

**Author & Tag Discovery**
- `GET /authors/{author_name}/books` → Find works by specific author
- `GET /tags` → Browse all available tags with usage counts

**User Content**
- `GET /users/{user_id}/to-read` → Access user's reading wishlist

**Rating Management (Authenticated)**
- `POST /ratings` → Submit or update book rating (requires valid token)

**Operational Endpoints**
- `GET /healthz` → Service availability check
- `GET /metrics` → Runtime statistics
- `GET /docs` → Interactive API explorer

## Technical Foundation

| Component | Purpose |
|-----------|---------|
| FastAPI | High-performance async web framework |
| MongoDB | Flexible schema document store |
| Pydantic | Runtime type checking and data validation |
| Pandas | Batch data transformation during import |
| Docker | Isolated environment orchestration |
| Uvicorn | Lightning-fast ASGI application server |

## Deployment Instructions

### Method A: Containerized Setup (Recommended)

**Step 1:** Obtain source code
```bash
git clone <repository-url>
cd Lab-Assignment-1
```

**Step 2:** Launch service stack
```bash
docker-compose up -d
```

**Step 3:** Populate database
```bash
# Allow containers to fully initialize, then:
docker-compose exec api python ingest/loaddata.py
```

**Step 4:** Verify deployment
- REST API → http://localhost:8000
- Documentation UI → http://localhost:8000/docs
- Database Admin → http://localhost:8081 (credentials: admin/password)

### Method B: Native Installation

**Prerequisites Checklist**
- Python 3.11 or newer
- MongoDB 7.0 or newer
- Git version control

**Environment Preparation**
```bash
python -m venv myenv
myenv\Scripts\activate
pip install -r requirements.txt
```

**Runtime Configuration**
```bash
set MONGODB_URI=mongodb://localhost:27017
set DB_NAME=books
set API_KEY=dev-key
```

**Database Initialization**
```bash
# Via Docker container:
docker run -d -p 27017:27017 --name mongodb mongo:7.0

# Alternative: Native MongoDB installation per official docs
```

**Data Import**
```bash
python ingest/loaddata.py
```

**Service Launch**
```bash
uvicorn app.main:app --reload
```

## Configuration Reference

### Environment Parameters

| Key | Default Value | Function |
|-----|---------------|----------|
| `MONGODB_URI` | `mongodb://localhost:27017` | Database connection endpoint |
| `DB_NAME` | `books` | Target database identifier |
| `API_KEY` | `dev-key` | Authentication token for protected routes |
| `INGEST_MODE` | `samples` | Import scope selector (samples/full) |
| `CSV_BASE` | (none) | Filesystem path for CSV data sources |

### Import Script Options

The data loader (`ingest/loaddata.py`) accepts various execution modes:

```bash
# Import sample subset (default behavior)
python ingest/loaddata.py --mode samples

# Complete dataset import
python ingest/loaddata.py --mode full

# Custom filesystem source
python ingest/loaddata.py --mode full --base /path/to/csvs

# Selective collection import
python ingest/loaddata.py --collections books ratings
```

## Client Usage Patterns

### Query Books with Criteria
```bash
curl "http://localhost:8000/books?q=orwell&year_from=1930&year_to=1950&sort=avg&order=desc&page=1&page_size=10"
```

### Fetch Individual Record
```bash
curl "http://localhost:8000/books/170"
```

### Submit Authenticated Rating
```bash
curl -X POST "http://localhost:8000/ratings" \
  -H "x-api-key: dev-key" \
  -H "Content-Type: application/json" \
  -d '{"user_id": 2001, "book_id": 170, "rating": 5}'
```

### Retrieve Rating Analytics
```bash
curl "http://localhost:8000/books/170/ratings/summary"
```

## Data Model Overview

### MongoDB Collections

| Collection | Contents |
|------------|----------|
| `books` | Core bibliographic metadata |
| `ratings` | User evaluations (1-5 scale) |
| `tags` | Category label definitions |
| `book_tags` | Many-to-many tag associations |
| `to_read` | User wishlist entries |

### Entity Relationships
* Books link to ratings via `book_id` field
* Books connect to tags through `goodreads_book_id` in junction table
* Tag definitions map to book associations via `tag_id`
* User wishlists reference books through `book_id` foreign key

## Security Model

Write operations demand authentication via header token:

```bash
curl -H "x-api-key: dev-key" http://localhost:8000/ratings
```

## Observability

* Service status: `GET /healthz`
* Performance data: `GET /metrics`
* Request audit trail: JSON-formatted console output
* Traffic control: 60 request/minute ceiling per client IP

## Source Data

### GoodBooks-10k Dataset Composition
* 10,000 curated literary titles with comprehensive metadata
* Over 6 million user-submitted ratings
* Extensive tagging taxonomy with relationship mappings
* Author attribution and temporal publication data

Data repository: [zygmuntz/goodbooks-10k on GitHub](https://github.com/zygmuntz/goodbooks-10k)

## Service Architecture

```
Container Network (Bridge Mode)
│
├── MongoDB Service (mongo:7.0)
│   ├── Internal Port: 27017
│   └── Volume: Persistent database storage
│
└── FastAPI Service (python:3.11-slim)
    ├── Internal Port: 8000
    └── Mounts: Application code and data ingestion modules
```

## API Testing Tools

Interactive documentation interfaces:
- **OpenAPI Explorer**: http://localhost:8000/docs
- **ReDoc Interface**: http://localhost:8000/redoc

Both provide schema browsing and request testing capabilities.

## Directory Layout

```
Project Root/
├── app/
│   └── main.py              # Primary application logic
├── ingest/
│   └── loaddata.py          # CSV import utility
├── docker-compose.yml       # Multi-container orchestration
├── Dockerfile              # Application image specification
├── mongo-init.js           # Database bootstrap script
├── requirements.txt        # Python package manifest
└── README.md              # Documentation (this file)
```

## Contribution Workflow

1. Create repository fork
2. Establish feature development branch
3. Implement changes with clear commits
4. Execute test suite to verify stability
5. Submit pull request with detailed description

## Legal Notice

This implementation is provided as academic coursework for Advanced Database Systems.

## Diagnostic Guide

### Database Connectivity Problems
- Confirm MongoDB process is active and listening
- Validate connection string syntax in environment configuration
- Test network reachability to database host/port
- Review container logs if using Docker deployment

### Token Authentication Rejection
- Double-check API_KEY environment variable value
- Ensure header name matches exactly: `x-api-key`
- Verify token string matches configured value without whitespace

### Import Process Failures
- Ensure CSV files are readable at specified paths or URLs
- Verify adequate disk space on MongoDB storage volume
- Confirm data column types align with schema constraints
- Check network connectivity for remote CSV sources

### Container Orchestration Issues
- Verify Docker Engine and Compose plugin installation
- Identify port conflicts on 8000, 27017, or 8081
- Restart complete stack: `docker-compose restart`
- Inspect container status: `docker-compose ps`

### Log Access

**Docker Environment:**
```bash
docker-compose logs -f api
docker-compose logs -f mongodb
```

**Native Installation:**
Application logs stream to stdout in JSON format

## Support Resources

1. Consult diagnostic guide above
2. Review OpenAPI documentation at `/docs` endpoint
3. Examine application logs for error traces
4. Submit issue via repository tracker with:
   - Environment details (Docker/native)
   - Steps to reproduce problem
   - Relevant log excerpts
