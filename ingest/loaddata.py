"""
Data ingestion module for GoodBooks-10k dataset
Loads CSV data from remote or local sources into MongoDB collections
"""
import pandas as pd
import pymongo
from dotenv import load_dotenv
import os

load_dotenv()


def establish_database_connection():
    """Initialize MongoDB client and return database references"""
    connection_uri = os.getenv("MONGODB_URI")
    mongo_client = pymongo.MongoClient(connection_uri)
    target_database = mongo_client["books"]
    books_collection = target_database["books"]
    return mongo_client, target_database, books_collection


def enforce_data_types(dataframe: pd.DataFrame, type_specifications: dict) -> pd.DataFrame:
    """
    Apply type constraints to dataframe columns and filter invalid rows
    
    Args:
        dataframe: Input pandas DataFrame
        type_specifications: Dictionary mapping column names to target types
        
    Returns:
        Cleaned DataFrame with enforced types
    """
    relevant_columns = [col for col in type_specifications.keys() if col in dataframe.columns]
    cleaned_df = dataframe[relevant_columns].copy()
    
    for column_name, target_type in type_specifications.items():
        if column_name not in cleaned_df.columns:
            continue
            
        if target_type == "long":
            cleaned_df.loc[:, column_name] = pd.to_numeric(cleaned_df[column_name], errors="coerce")
            cleaned_df = cleaned_df.dropna(subset=[column_name])
            cleaned_df.loc[:, column_name] = cleaned_df[column_name].astype("int64")
            
        elif target_type == "double":
            cleaned_df.loc[:, column_name] = pd.to_numeric(cleaned_df[column_name], errors="coerce")
            cleaned_df.loc[:, column_name] = cleaned_df[column_name].astype("float64")
            
        elif target_type == "string":
            cleaned_df.loc[:, column_name] = cleaned_df[column_name].astype(str)
    
    return cleaned_df


def retrieve_csv_data(file_location: str, column_types: dict):
    """
    Load CSV data from URL or filesystem path
    
    Args:
        file_location: HTTP URL or absolute file path
        column_types: Type specifications for data validation
        
    Returns:
        Pandas DataFrame with validated data
    """
    # Determine if source is remote or local
    if file_location.startswith("http://") or file_location.startswith("https://"):
        raw_data = pd.read_csv(file_location)
    else:
        if not os.path.exists(file_location):
            raise FileNotFoundError(f"CSV file not found: {file_location}")
        raw_data = pd.read_csv(file_location)
    
    # Apply type enforcement if specified
    if column_types:
        raw_data = enforce_data_types(raw_data, column_types)
    
    return raw_data


def execute_data_import():
    """
    Main import routine: loads all collections from GoodBooks dataset
    """
    mongo_client, target_db, _ = establish_database_connection()
    collection_names = ['books', 'ratings', 'tags', 'book_tags', 'to_read']

    type_definitions = {
        'books': {
            'book_id': 'long',
            'goodreads_book_id': 'long',
            'title': 'string',
            'authors': 'string',
            'original_publication_year': 'long',
            'average_rating': 'double',
            'ratings_count': 'long',
            'image_url': 'string',
            'small_image_url': 'string',
        },
        'ratings': {
            'user_id': 'long',
            'book_id': 'long',
            'rating': 'long',
        },
        'tags': {
            'tag_id': 'long',
            'tag_name': 'string',
        },
        'book_tags': {
            'goodreads_book_id': 'long',
            'tag_id': 'long',
            'count': 'long',
        },
        'to_read': {
            'user_id': 'long',
            'book_id': 'long',
        },
    }
    
    # Process each collection sequentially
    for collection_identifier in collection_names:
        target_collection = target_db[collection_identifier]
        
        # Construct remote data source URL
        csv_url = f"https://raw.githubusercontent.com/zygmuntz/goodbooks-10k/master/samples/{collection_identifier}.csv"
        
        # Load and validate data
        dataset = retrieve_csv_data(csv_url, type_definitions.get(collection_identifier, {}))
        
        # Insert records one by one (batch insert alternative available)
        for row_index, row_data in dataset.iterrows():
            document = row_data.to_dict()
            target_collection.insert_one(document)
    
    print("Data loaded successfully")


if __name__ == "__main__":
    execute_data_import()
