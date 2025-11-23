"""
RESTful API service for GoodBooks dataset
Provides comprehensive access to book catalog, ratings, tags, and user reading lists
"""
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, Query, HTTPException, Depends, Request, Header, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pymongo import MongoClient
from pymongo.errors import PyMongoError
import os
import time
import hashlib
import json
import threading

# Configuration from environment
CONNECTION_STRING = os.getenv("MONGO_URI", os.getenv("MONGODB_URI", "mongodb://localhost:27017"))
DATABASE_NAME = os.getenv("DB_NAME", "books")
AUTH_TOKEN = os.getenv("API_KEY", "dev-key")

# Initialize MongoDB connection
mongo_client = MongoClient(CONNECTION_STRING)
database = mongo_client[DATABASE_NAME]

# Create FastAPI application instance
api_app = FastAPI(title="GoodBooks API (MongoDB)")

# Application startup timestamp for metrics
SERVICE_START_TIME = time.time()

# Thread-safe lock for logging operations
log_mutex = threading.Lock()


# ============ Data Models ============

class BookModel(BaseModel):
    """Bibliographic record representation"""
    book_id: int
    goodreads_book_id: int
    title: str
    authors: str
    original_publication_year: int
    average_rating: float
    ratings_count: int
    image_url: str
    small_image_url: str


class RatingSubmission(BaseModel):
    """User rating input structure"""
    user_id: int
    book_id: int
    rating: int = Field(ge=1, le=5, description="Star rating from 1 to 5")


class TagModel(BaseModel):
    """Category tag definition"""
    tag_id: int
    tag_name: str
    book_count: Optional[int] = None


class BookTagRelation(BaseModel):
    """Book-to-tag association"""
    goodreads_book_id: int
    tag_id: int
    count: int


class ReadingListEntry(BaseModel):
    """User wishlist item"""
    user_id: int
    book_id: int


class RatingStatistics(BaseModel):
    """Aggregated rating metrics"""
    avg: float 
    count: int
    histogram: Dict[int, int]


class PaginatedData(BaseModel):
    """Generic paginated response wrapper"""
    items: List[Any]
    page: int
    page_size: int
    total: int


class ErrorResponse(BaseModel):
    """Standard error message format"""
    detail: str


class HealthStatus(BaseModel):
    """Health check response"""
    status: str  


# ============ Utility Functions ============

def build_error_response(status_code: int, message: str) -> JSONResponse:
    """Construct standardized error response"""
    return JSONResponse(status_code=status_code, content={"detail": message})


def verify_api_token(x_api_key: str = Header(alias="x-api-key")):
    """Validate authentication token from request header"""
    if x_api_key != AUTH_TOKEN:
        raise HTTPException(status_code=401, detail="invalid api key")
    return x_api_key


def check_pagination_params(page_num: int, items_per_page: int) -> tuple:
    """Validate pagination boundaries"""
    if page_num < 1:
        raise HTTPException(status_code=400, detail="page must be >= 1")
    if items_per_page < 1 or items_per_page > 100:
        raise HTTPException(status_code=400, detail="page_size must be in [1, 100]")
    return page_num, items_per_page


def sanitize_document(document: Dict[str, Any]) -> Dict[str, Any]:
    """Remove MongoDB ObjectId from response"""
    if document is None:
        return document
    cleaned = dict(document)
    if "_id" in cleaned:
        cleaned["_id"] = str(cleaned["_id"])
    return cleaned


# ============ Request Logging Middleware ============

@api_app.middleware("http")
async def audit_requests(request: Request, call_next):
    """Log all incoming HTTP requests with timing"""
    start_timestamp = time.time()
    response_obj = None
    try:
        response_obj = await call_next(request)
        return response_obj
    finally:
        elapsed_ms = int((time.time() - start_timestamp) * 1000)
        log_entry = {
            "route": str(request.url.path),
            "params": dict(request.query_params),
            "status": response_obj.status_code if response_obj else 500,
            "latency_ms": elapsed_ms,
            "client_ip": request.client.host if request.client else None,
            "ts": int(time.time()),
        }
        with log_mutex:
            print(json.dumps(log_entry))


# ============ System Endpoints ============

@api_app.get("/healthz")
def check_health():
    """Verify database connectivity and service availability"""
    try:
        mongo_client.admin.command("ping")
        return {"status": "ok"}
    except PyMongoError as error:
        raise HTTPException(status_code=500, detail=str(error))


@api_app.get("/metrics")
def get_metrics():
    """Retrieve runtime performance metrics"""
    uptime_seconds = int(time.time() - SERVICE_START_TIME)
    return {"uptime_s": uptime_seconds}


# ============ Book Endpoints ============

@api_app.get("/books", response_model=PaginatedData, responses={400: {"model": ErrorResponse}})
def query_books(
    q: Optional[str] = None,
    tag: Optional[str] = None,
    min_avg: Optional[float] = None,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    sort: str = Query("avg", pattern=r"^(avg|ratings_count|year|title)$"),
    order: str = Query("desc", pattern=r"^(asc|desc)$"),
    page: int = 1,
    page_size: int = Query(20, le=100),
):
    """
    Search and filter book catalog with pagination
    Supports text search, rating filters, publication year ranges, and tag filtering
    """
    page, page_size = check_pagination_params(page, page_size)

    # Build filter criteria
    query_filter: Dict[str, Any] = {}
    
    # Text search across title and authors
    if q:
        query_filter["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"authors": {"$regex": q, "$options": "i"}},
        ]
    
    # Rating threshold filter
    if min_avg is not None:
        query_filter["average_rating"] = {"$gte": float(min_avg)}
    
    # Publication year range filter
    year_constraints: Dict[str, Any] = {}
    if year_from is not None:
        year_constraints["$gte"] = year_from
    if year_to is not None:
        year_constraints["$lte"] = year_to
    if year_constraints:
        query_filter["original_publication_year"] = year_constraints

    # Tag-based filtering via junction table
    if tag:
        tag_record = database.tags.find_one({"tag_name": {"$regex": f"^{tag}$", "$options": "i"}})
        if not tag_record:
            return {"items": [], "page": page, "page_size": page_size, "total": 0}
        
        tag_identifier = tag_record.get("tag_id")
        book_tag_records = list(database.book_tags.find(
            {"tag_id": tag_identifier}, 
            {"goodreads_book_id": 1}
        ))
        external_book_ids = [rec["goodreads_book_id"] for rec in book_tag_records]
        
        if not external_book_ids:
            return {"items": [], "page": page, "page_size": page_size, "total": 0}
        
        query_filter["goodreads_book_id"] = {"$in": external_book_ids}

    # Determine sort field and direction
    field_mapping = {
        "avg": "average_rating",
        "ratings_count": "ratings_count",
        "year": "original_publication_year",
        "title": "title",
    }
    sort_direction = -1 if order == "desc" else 1

    # Execute query with pagination
    total_count = database.books.count_documents(query_filter)
    result_cursor = (
        database.books.find(query_filter)
        .sort([(field_mapping[sort], sort_direction)])
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    result_items = [sanitize_document(doc) for doc in result_cursor]
    
    return {
        "items": result_items, 
        "page": page, 
        "page_size": page_size, 
        "total": total_count
    }


@api_app.get("/books/{book_id}", response_model=BookModel, responses={404: {"model": ErrorResponse}})
def fetch_book_details(book_id: int, response: Response):
    """Retrieve complete information for specific book by ID"""
    book_record = database.books.find_one({"book_id": int(book_id)})
    
    if not book_record:
        raise HTTPException(status_code=404, detail="book not found")
    
    # Generate ETag for caching based on mutable fields
    cache_key_source = f"{book_record.get('book_id')}-{book_record.get('ratings_count')}-{book_record.get('average_rating')}".encode()
    cache_tag = hashlib.md5(cache_key_source).hexdigest()
    response.headers["ETag"] = cache_tag
    
    return sanitize_document(book_record)


@api_app.get("/books/{book_id}/tags", response_model=PaginatedData)
def fetch_book_tags(book_id: int, page: int = 1, page_size: int = Query(20, le=100)):
    """Retrieve all category tags associated with a book"""
    page, page_size = check_pagination_params(page, page_size)
    
    book_record = database.books.find_one({"book_id": int(book_id)})
    if not book_record:
        raise HTTPException(status_code=404, detail="book not found")
    
    external_id = book_record.get("goodreads_book_id")
    tag_associations = [
        assoc["tag_id"] 
        for assoc in database.book_tags.find({"goodreads_book_id": external_id}, {"tag_id": 1})
    ]
    
    total_tags = len(tag_associations)
    paginated_tag_ids = tag_associations[(page - 1) * page_size : (page - 1) * page_size + page_size]
    tag_records = [
        sanitize_document(tag) 
        for tag in database.tags.find({"tag_id": {"$in": paginated_tag_ids}})
    ]
    
    return {
        "items": tag_records, 
        "page": page, 
        "page_size": page_size, 
        "total": total_tags
    }


@api_app.get("/books/{book_id}/ratings/summary", response_model=RatingStatistics)
def compute_rating_statistics(book_id: int):
    """Calculate aggregated rating metrics and distribution for a book"""
    aggregation_pipeline = [
        {"$match": {"book_id": int(book_id)}},
        {"$group": {
            "_id": "$rating",
            "count": {"$sum": 1}
        }}
    ]
    
    distribution = {star: 0 for star in range(1, 6)}
    total_ratings = 0
    weighted_sum = 0
    
    for group in database.ratings.aggregate(aggregation_pipeline):
        star_value = int(group["_id"]) if group["_id"] is not None else 0
        rating_count = int(group["count"]) if group["count"] is not None else 0
        
        if 1 <= star_value <= 5:
            distribution[star_value] = rating_count
            total_ratings += rating_count
            weighted_sum += star_value * rating_count
    
    average_rating = (weighted_sum / total_ratings) if total_ratings else 0.0
    
    return {
        "avg": round(average_rating, 3), 
        "count": total_ratings, 
        "histogram": distribution
    }


# ============ Author Endpoints ============

@api_app.get("/authors/{author_name}/books", response_model=PaginatedData)
def find_books_by_author(
    author_name: str, 
    exact: bool = False, 
    page: int = 1, 
    page_size: int = Query(20, le=100)
):
    """Discover books by author name (supports partial or exact matching)"""
    page, page_size = check_pagination_params(page, page_size)
    
    if exact:
        author_filter = {"authors": {"$regex": f"^{author_name}$", "$options": "i"}}
    else:
        author_filter = {"authors": {"$regex": author_name, "$options": "i"}}
    
    total_matches = database.books.count_documents(author_filter)
    matching_books = [
        sanitize_document(book) 
        for book in database.books.find(author_filter)
        .skip((page - 1) * page_size)
        .limit(page_size)
    ]
    
    return {
        "items": matching_books, 
        "page": page, 
        "page_size": page_size, 
        "total": total_matches
    }


# ============ Tag Endpoints ============

@api_app.get("/tags", response_model=PaginatedData)
def browse_tags(page: int = 1, page_size: int = Query(20, le=100)):
    """List all available tags with associated book counts"""
    page, page_size = check_pagination_params(page, page_size)
    
    total_tags = database.tags.count_documents({})
    tag_records = list(
        database.tags.find({})
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    
    # Calculate book count per tag via aggregation
    tag_identifiers = [tag["tag_id"] for tag in tag_records]
    count_aggregation = database.book_tags.aggregate([
        {"$match": {"tag_id": {"$in": tag_identifiers}}},
        {"$group": {"_id": "$tag_id", "cnt": {"$sum": 1}}},
    ])
    
    counts_by_tag = {result["_id"]: result["cnt"] for result in count_aggregation}
    
    enriched_tags = []
    for tag in tag_records:
        enriched = sanitize_document(tag)
        enriched["book_count"] = int(counts_by_tag.get(tag["tag_id"], 0))
        enriched_tags.append(enriched)
    
    return {
        "items": enriched_tags, 
        "page": page, 
        "page_size": page_size, 
        "total": total_tags
    }


# ============ User Endpoints ============

@api_app.get("/users/{user_id}/to-read", response_model=PaginatedData)
def fetch_user_reading_list(user_id: int, page: int = 1, page_size: int = Query(20, le=100)):
    """Retrieve user's reading wishlist with book details"""
    page, page_size = check_pagination_params(page, page_size)
    
    # Aggregate pipeline to join wishlist with book data
    join_pipeline = [
        {"$match": {"user_id": int(user_id)}},
        {"$lookup": {
            "from": "books",
            "localField": "book_id",
            "foreignField": "book_id",
            "as": "book_info",
        }},
        {"$unwind": "$book_info"},
        {"$skip": (page - 1) * page_size},
        {"$limit": page_size},
    ]
    
    enriched_items = [
        sanitize_document(entry["book_info"]) 
        for entry in database.to_read.aggregate(join_pipeline)
    ]
    total_entries = database.to_read.count_documents({"user_id": int(user_id)})
    
    return {
        "items": enriched_items, 
        "page": page, 
        "page_size": page_size, 
        "total": total_entries
    }


# ============ Rating Endpoints ============

@api_app.post(
    "/ratings", 
    status_code=201, 
    response_model=HealthStatus, 
    responses={
        200: {"model": HealthStatus},
        201: {"model": HealthStatus},
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    }, 
    dependencies=[Depends(verify_api_token)]
)
def submit_or_update_rating(rating_data: RatingSubmission, response: Response):
    """Create new rating or update existing one (requires authentication)"""
    update_result = database.ratings.update_one(
        {"user_id": rating_data.user_id, "book_id": rating_data.book_id},
        {"$set": rating_data.model_dump()},
        upsert=True,
    )
    
    if update_result.upserted_id:
        response.status_code = 201
        return {"status": "created"}
    
    # Existing record was updated
    response.status_code = 200
    return {"status": "updated"}


# Expose app as 'app' for uvicorn
app = api_app


