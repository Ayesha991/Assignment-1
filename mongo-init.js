const targetDB = db.getSiblingDB('books');

targetDB.createCollection('books', {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "book_id",
        "title",
        "authors",
        "goodreads_book_id", 
        "original_publication_year",
        "ratings_count",
        "average_rating",
        "small_image_url",
        "image_url"
      ],
      properties: {
        book_id: { 
          bsonType: "long",
          description: "Primary identifier for book record"
        },
        title: { 
          bsonType: "string",
          description: "Book title text"
        },
        authors: { 
          bsonType: "string",
          description: "Comma-separated author names"
        },
        goodreads_book_id: { 
          bsonType: "long",
          description: "External Goodreads platform ID"
        },
        original_publication_year: { 
          bsonType: "long",
          description: "Year of first publication"
        },
        ratings_count: { 
          bsonType: "long",
          description: "Total number of submitted ratings"
        },
        average_rating: { 
          bsonType: "double",
          description: "Mean rating value across all users"
        },
        small_image_url: { 
          bsonType: "string",
          description: "Thumbnail cover image URL"
        },
        image_url: { 
          bsonType: "string",
          description: "Full-size cover image URL"
        }
      }
    }
  }
});

targetDB.createCollection('ratings', {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["rating", "book_id", "user_id"],
      properties: {
        rating: { 
          bsonType: "long",
          minimum: 1,
          maximum: 5,
          description: "Star rating from 1 to 5"
        },
        book_id: { 
          bsonType: "long",
          description: "Reference to rated book"
        },
        user_id: { 
          bsonType: "long",
          description: "User who submitted rating"
        }
      }
    }
  }
});
targetDB.createCollection('tags', {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tag_name", "tag_id"],
      properties: {
        tag_name: { 
          bsonType: "string",
          description: "Display label for category"
        },
        tag_id: { 
          bsonType: "long",
          description: "Unique tag identifier"
        }
      }
    }
  }
});

targetDB.createCollection('book_tags', {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["count", "tag_id", "goodreads_book_id"],
      properties: {
        count: { 
          bsonType: "long",
          description: "Frequency of tag application"
        },
        tag_id: { 
          bsonType: "long",
          description: "Reference to category"
        },
        goodreads_book_id: { 
          bsonType: "long",
          description: "Reference to book via external ID"
        }
      }
    }
  }
});

targetDB.createCollection('to_read', {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["book_id", "user_id"],
      properties: {
        book_id: { 
          bsonType: "long",
          description: "Book marked for future reading"
        },
        user_id: { 
          bsonType: "long",
          description: "User maintaining this wishlist"
        }
      }
    }
  }
});

targetDB.books.createIndex({ "book_id": 1 }, { unique: true, name: "idx_books_primary" });
targetDB.books.createIndex({ "goodreads_book_id": 1 }, { name: "idx_books_external_id" });
targetDB.books.createIndex({ "title": "text", "authors": "text" }, { name: "idx_books_fulltext" });
targetDB.books.createIndex({ "average_rating": 1 }, { name: "idx_books_rating_sort" });
targetDB.books.createIndex({ "original_publication_year": 1 }, { name: "idx_books_year_filter" });

targetDB.ratings.createIndex({ "user_id": 1, "book_id": 1 }, { unique: true, name: "idx_ratings_composite" });
targetDB.ratings.createIndex({ "book_id": 1 }, { name: "idx_ratings_by_book" });
targetDB.ratings.createIndex({ "user_id": 1 }, { name: "idx_ratings_by_user" });

targetDB.tags.createIndex({ "tag_id": 1 }, { unique: true, name: "idx_tags_primary" });
targetDB.tags.createIndex({ "tag_name": 1 }, { name: "idx_tags_by_name" });

targetDB.book_tags.createIndex({ "goodreads_book_id": 1, "tag_id": 1 }, { unique: true, name: "idx_book_tags_composite" });
targetDB.book_tags.createIndex({ "tag_id": 1 }, { name: "idx_book_tags_by_tag" });

targetDB.to_read.createIndex({ "user_id": 1, "book_id": 1 }, { unique: true, name: "idx_to_read_composite" });
targetDB.to_read.createIndex({ "user_id": 1 }, { name: "idx_to_read_by_user" });

print("Schema initialization complete");
