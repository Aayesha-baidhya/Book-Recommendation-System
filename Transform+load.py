from pyspark.sql import SparkSession
from pyspark.sql.functions import col, when, concat_ws, round, regexp_replace
from pyspark.sql.types import FloatType, IntegerType
import sys
import os
import urllib.parse
import time
import glob
import shutil
import io
import json
import psycopg2
import pandas as pd
from sqlalchemy import create_engine

# Set UTF-8 encoding for console output
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def create_spark_session(app_name="GoodreadsTransformer", local_mode=True):
    """Create and configure a Spark session with cross-platform support"""
    builder = SparkSession.builder.appName(app_name)
    
    if local_mode:
        builder = (builder
                  .master("local[*]")
                  .config("spark.driver.memory", "8g")
                  .config("spark.driver.maxResultSize", "8g")
                  .config("spark.executor.memory", "8g")
                  .config("spark.sql.shuffle.partitions", "8")
                  .config("spark.sql.adaptive.enabled", "true")
                  .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
                  .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer")
                  .config("spark.sql.legacy.timeParserPolicy", "LEGACY"))
    
    # Windows-specific configurations
    if os.name == 'nt':
        builder.config("spark.hadoop.fs.file.impl", "org.apache.hadoop.fs.LocalFileSystem")
        if 'HADOOP_HOME' in os.environ:
            builder.config("spark.hadoop.home.dir", os.environ['HADOOP_HOME'])
    
    return builder.getOrCreate()


def normalize_path(path):
    """Convert any path to Spark-compatible URI format (works on both Windows and Linux)"""
    if '://' in path:  # Already a URI
        return path
    
    abs_path = os.path.abspath(path)
    # Convert to forward slashes for Spark compatibility
    abs_path = abs_path.replace('\\', '/')
    
    # Handle Windows paths
    if os.name == 'nt' and abs_path[1] == ':':
        return f"file:///{abs_path}"
    return f"file://{abs_path}"


def ensure_output_dir(output_uri):
    """Ensure output directory exists (cross-platform)"""
    if output_uri.startswith("file://"):
        parsed = urllib.parse.urlparse(output_uri)
        path = parsed.path
        # Remove leading slash on Windows
        if os.name == 'nt' and path.startswith('/'):
            path = path[1:]
        os.makedirs(path, exist_ok=True)


def transform_book_data(spark, input_path, output_path):
    """Process book JSON data with proper path handling"""
    try:
        input_uri = normalize_path(input_path)
        df = spark.read.json(input_uri)
        
        transformed_df = df.select(
            col("book_id"),
            regexp_replace(col("title"), r'\\"', '').alias("title"),  # Replace \" with blank
            regexp_replace(col("title_without_series"), r'\\"', '').alias("title_without_series"),
            round(
                when(col("average_rating").rlike(r"^\d+(\.\d+)?$"), 
                     col("average_rating").cast(FloatType()))
                .otherwise(0.0),
                3
            ).alias("avg_rating"),
            concat_ws(".", col("authors.author_id")).alias("author_ids"),
            col("publication_year").alias("year"),
            col("publication_month").alias("month"),
            col("publication_day").alias("day"),
            col("url"),
            col("image_url").alias("img"),
            when(col("ratings_count").rlike(r"^\d+$"), col("ratings_count").cast(IntegerType()))
              .otherwise(0)
              .alias("ratings_count")
        ).filter(col("book_id").isNotNull())
        
        # Cache the DataFrame for reuse
        transformed_df.cache()
        
        # Get count first (triggers caching)
        record_count = transformed_df.count()
        print(f"Number of books to process: {record_count}")
        
        # Save to JSON file using write operation instead of collect
        final_json_path = os.path.join(output_path, "books_titles.json")
        os.makedirs(output_path, exist_ok=True)
        
        # Use Spark's JSON writer with single partition to avoid collect()
        temp_output = os.path.join(output_path, "temp_books")
        
        (transformed_df
         .coalesce(1)  # Single partition for single file output
         .write
         .mode("overwrite")
         .option("multiline", "true")
         .json(temp_output))
        
        # Find and move the JSON file
        json_files = []
        for root, dirs, files in os.walk(temp_output):
            for file in files:
                if file.endswith('.json') and file.startswith('part-'):
                    json_files.append(os.path.join(root, file))
        
        if json_files:
            # Move the first (and should be only) JSON file to final location
            shutil.move(json_files[0], final_json_path)
            # Clean up temp directory
            shutil.rmtree(temp_output, ignore_errors=True)
            
            print(f"Saved books data to: {final_json_path}")
        else:
            print("Warning: No JSON output file found")
        
        print(f"Number of books processed: {record_count}")
        
        return transformed_df
        
    except Exception as e:
        print(f"Error processing book data: {str(e)}", file=sys.stderr)
        raise


def transform_author_data(spark, input_path, output_path):
    """Process author JSON data keeping only specific fields and save as JSON"""
    try:
        input_uri = normalize_path(input_path)
        df = spark.read.json(input_uri)
        
        transformed_df = df.select(
            col("author_id").alias("id"),
            regexp_replace(col("name"), r'\\"', '').alias("name"),
            round(
                when(col("average_rating").rlike(r"^\d+(\.\d+)?$"), 
                     col("average_rating").cast(FloatType()))
                .otherwise(0.0),
                3
            ).alias("average_rating"),
            when(col("ratings_count").rlike(r"^\d+$"), col("ratings_count").cast(IntegerType()))
              .otherwise(0)
              .alias("rating_count")
        ).filter(col("author_id").isNotNull())
        
        # Cache the DataFrame for reuse
        transformed_df.cache()
        
        # Get count first (triggers caching)
        record_count = transformed_df.count()
        print(f"Number of authors to process: {record_count}")
        
        # Save to JSON file using write operation instead of collect
        final_json_path = os.path.join(output_path, "authors.json")
        os.makedirs(output_path, exist_ok=True)
        
        # Use Spark's JSON writer with single partition to avoid collect()
        temp_output = os.path.join(output_path, "temp_authors")
        
        (transformed_df
         .coalesce(1)  # Single partition for single file output
         .write
         .mode("overwrite")
         .option("multiline", "true")
         .json(temp_output))
        
        # Find and move the JSON file
        json_files = []
        for root, dirs, files in os.walk(temp_output):
            for file in files:
                if file.endswith('.json') and file.startswith('part-'):
                    json_files.append(os.path.join(root, file))
        
        if json_files:
            # Move the first (and should be only) JSON file to final location
            shutil.move(json_files[0], final_json_path)
            # Clean up temp directory
            shutil.rmtree(temp_output, ignore_errors=True)
            
            print(f"Saved authors data to: {final_json_path}")
        else:
            print("Warning: No JSON output file found")
        
        print(f"Number of authors processed: {record_count}")
        
        return transformed_df
        
    except Exception as e:
        print(f"Error processing author data: {str(e)}", file=sys.stderr)
        raise


def create_postgres_tables(pg_un, pg_pw, pg_host):
    """Create PostgreSQL tables with correct schema."""
    conn = None
    cursor = None
    
    try:
        conn = psycopg2.connect(
            dbname="postgres",
            user=pg_un,  
            password=pg_pw,  
            host=pg_host,
            port="5432"
        )
        cursor = conn.cursor()
        
        print("Successfully connected to PostgreSQL database")

        create_table_queries = [
            """
            CREATE TABLE IF NOT EXISTS books (
                book_id TEXT,
                title TEXT,
                title_without_series TEXT,
                avg_rating FLOAT,
                author_ids TEXT,
                year INT,
                month INT,
                day INT,
                url TEXT,
                img TEXT,
                ratings_count INT
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS authors (
                id TEXT,
                name TEXT,
                average_rating FLOAT,
                rating_count INT
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS book_id_map (
                book_id_csv TEXT,
                book_id TEXT
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS goodreads_interactions (
                user_id TEXT,
                book_id TEXT,
                is_read INT,
                rating FLOAT,
                is_reviewed INT
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS liked_books (
                id TEXT,
                user_id TEXT,
                book_id TEXT,
                rating INT,
                title TEXT
            );
            """
        ]
        
        for query in create_table_queries:
            cursor.execute(query)
        conn.commit()
        print("PostgreSQL tables created successfully")
        
    except Exception as e:
        print(f"Error creating tables: {e}")
        raise
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def load_with_copy_fast(input_dir, pg_un, pg_pw, pg_host):
    """Load large tables using COPY for maximum speed."""
    conn = None
    cursor = None
    
    try:
        conn = psycopg2.connect(
            dbname="postgres",
            user=pg_un,  
            password=pg_pw,  
            host=pg_host,
            port="5432"
        )
        cursor = conn.cursor()
        
        # Large tables to load with COPY (fastest)
        copy_tables = [
            (os.path.join(input_dir, "goodreads_interactions.csv"), "goodreads_interactions", True),
            (os.path.join(input_dir, "book_id_map.csv"), "book_id_map", False),
            (os.path.join(input_dir,  "liked_books.csv"), "liked_books", True)
        ]
        
        for csv_path, table_name, has_header in copy_tables:
            if not os.path.exists(csv_path):
                print(f"File not found: {csv_path}")
                continue
                
            print(f"FAST LOAD (COPY): Loading {table_name} from {csv_path}...")
            start_time = time.time()
            
            with open(csv_path, 'r', encoding='utf-8') as f:
                if has_header:
                    next(f)  # Skip header row
                
                cursor.copy_expert(f"COPY {table_name} FROM STDIN WITH CSV", f)
            
            conn.commit()
            end_time = time.time()
            print(f"Successfully loaded {table_name} in {end_time - start_time:.2f} seconds")
            
    except Exception as e:
        print(f"Error during COPY load: {e}")
        if conn:
            conn.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def load_df_to_postgres(spark, df, table_name, pg_un, pg_pw, pg_host, db_name="postgres"):
    """
    Loads a Spark DataFrame to a PostgreSQL table using JDBC.

    Args:
        spark (SparkSession): The active SparkSession.
        df (DataFrame): The DataFrame to load.
        table_name (str): The name of the target table in PostgreSQL.
        pg_un (str): PostgreSQL username.
        pg_pw (str): PostgreSQL password.
        pg_host (str): PostgreSQL host.
        db_name (str): PostgreSQL database name.
    """
    jdbc_url = f"jdbc:postgresql://{pg_host}:5432/{db_name}"
    
    try:
        df.write \
          .format("jdbc") \
          .option("url", jdbc_url) \
          .option("dbtable", table_name) \
          .option("user", pg_un) \
          .option("password", pg_pw) \
          .option("charSet", "UTF-8") \
          .option("driver", "org.postgresql.Driver") \
          .mode("overwrite") \
          .save()
        print(f"Successfully loaded data into table '{table_name}'.")
    except Exception as e:
        print(f"Error loading data to PostgreSQL: {e}")
        raise


if __name__ == "__main__":
    if len(sys.argv) != 9:
        
        
        sys.exit(1)
        
    # Set Hadoop home if on Windows (only if not already set)
    if os.name == 'nt' and 'HADOOP_HOME' not in os.environ:
        os.environ['HADOOP_HOME'] = 'C:\\hadoop'
        
    spark = create_spark_session(local_mode=True)
    spark.sparkContext.setLogLevel("WARN")
    
    try:
        books_input = sys.argv[1]
        books_output = sys.argv[2]
        authors_input = sys.argv[3]
        authors_output = sys.argv[4]
        pg_un = sys.argv[5]
        pg_pw = sys.argv[6]
        pg_host = sys.argv[7]
        input_dir = sys.argv[8]

        print("Processing books data...")
        books_data = transform_book_data(spark, books_input, books_output)
        
        print("\nProcessing authors data...")
        author_data = transform_author_data(spark, authors_input, authors_output)
        
        print("\nAll files have been processed and saved as JSON files:")
        books_json = os.path.join(books_output, "books_titles.json")
        authors_json = os.path.join(authors_output, "authors.json")
        
        print(f"- Books: {books_json}")
        print(f"- Authors: {authors_json}")
        print(f"\nFile sizes:")
        
        if os.path.exists(books_json):
            print(f"- Books JSON: {os.path.getsize(books_json):,} bytes")
        else:
            print("- Books JSON: Not found")
            
        if os.path.exists(authors_json):
            print(f"- Authors JSON: {os.path.getsize(authors_json):,} bytes")
        else:
            print("- Authors JSON: Not found")

        # Create PostgreSQL tables and load data
        print("\nCreating PostgreSQL tables...")
        create_postgres_tables(pg_un, pg_pw, pg_host)
        
        print("Loading data to PostgreSQL...")
        load_df_to_postgres(spark, books_data, 'books', pg_un, pg_pw, pg_host)
        load_df_to_postgres(spark, author_data, 'authors', pg_un, pg_pw, pg_host)
        
        print("Data loading completed successfully!")
        
        # Load CSV files if they exist
        print("\nLoading CSV files using COPY...")
        load_with_copy_fast(input_dir, pg_un, pg_pw, pg_host)
            
    except Exception as e:
        print(f"Error during processing: {str(e)}", file=sys.stderr)
        raise
    finally:
        spark.stop()