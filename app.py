from flask import Flask, request, jsonify, render_template_string, render_template
from flask_cors import CORS
import psycopg2
import psycopg2.extras
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import json

app = Flask(__name__)
# Configure CORS for React integration
CORS(app, origins=["http://localhost:3000", "http://localhost:3001", "http://127.0.0.1:3000","http://localhost:8080"])

# Database configuration
DB_CONFIG = {
    "dbname": "postgres",
    "user": "postgres", 
    "password": "1234",
    "host": "localhost",
    "port": "5432"
}

# Global variables for ML models
vectorizer = None
tfidf_matrix = None
books_df = None

class DatabaseManager:
    def __init__(self):
        self.connection = None
        
    def connect(self):
        try:
            self.connection = psycopg2.connect(**DB_CONFIG)
            return True
        except Exception as e:
            print(f"Database connection error: {e}")
            return False
    
    def disconnect(self):
        if self.connection:
            self.connection.close()
    
    def execute_query(self, query, params=None, fetch=True):
        try:
            cursor = self.connection.cursor(cursor_factory=psycopg2.extras.DictCursor)
            cursor.execute(query, params)
            
            if fetch:
                result = cursor.fetchall()
                cursor.close()
                return [dict(row) for row in result]
            else:
                self.connection.commit()
                cursor.close()
                return True
        except Exception as e:
            print(f"Query execution error: {e}")
            if self.connection:
                self.connection.rollback()
            return None

db = DatabaseManager()

def initialize_search_system():
    """Initialize TF-IDF vectorizer for book search"""
    global vectorizer, tfidf_matrix, books_df
    
    if not db.connect():
        print("Failed to connect to database for search initialization")
        return
    
    # Get all books with titles for search
    query = """
        SELECT book_id, title, title_without_series, avg_rating, ratings_count, img, url
        FROM books 
        WHERE title_without_series IS NOT NULL 
        AND title_without_series != ''
        AND ratings_count > 5
        ORDER BY ratings_count DESC
    """
    
    books_data = db.execute_query(query)
    if not books_data:
        print("No books data found for search system")
        return
    
    books_df = pd.DataFrame(books_data)
    
    # Prepare titles for search
    books_df["mod_title"] = books_df["title_without_series"].fillna("").str.replace(r"[^a-zA-Z0-9 ]", "", regex=True)
    books_df["mod_title"] = books_df["mod_title"].str.lower().str.strip()
    books_df["mod_title"] = books_df["mod_title"].str.replace(r"\s+", " ", regex=True)
    books_df = books_df[books_df["mod_title"].str.len() > 0]
    
    # Initialize TF-IDF vectorizer
    vectorizer = TfidfVectorizer(max_features=5000, stop_words='english')
    tfidf_matrix = vectorizer.fit_transform(books_df["mod_title"])
    
    print(f"Search system initialized with {len(books_df)} books")

# API Health Check
@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint for React frontend"""
    return jsonify({
        'status': 'healthy',
        'message': 'Flask API is running',
        'database_connected': db.connect() if db else False
    })

@app.route('/')
def index():
    """Basic HTML page for testing (can be removed if only serving API)"""
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Book Recommendation API</title>
    </head>
    <body>
        <h1>Book Recommendation API</h1>
        <p>API is running. Use endpoints like /api/search, /api/popular-books, etc.</p>
        <p>React frontend should connect to these endpoints.</p>
    </body>
    </html>
    '''

@app.route('/api/search', methods=['GET'])
def search_books():
    """Search books by title using TF-IDF similarity"""
    try:
        query = request.args.get('q', '').strip()
        if not query:
            return jsonify([])
        
        if vectorizer is None or tfidf_matrix is None:
            return jsonify({'error': 'Search system not initialized'}), 500
        
        # Process query
        processed_query = re.sub(r"[^a-zA-Z0-9 ]", "", query.lower()).strip()
        processed_query = re.sub(r"\s+", " ", processed_query)
        
        if not processed_query:
            return jsonify([])
        
        # Calculate similarity
        query_vec = vectorizer.transform([processed_query])
        similarity = cosine_similarity(query_vec, tfidf_matrix).flatten()
        
        # Get top 20 results
        top_indices = np.argpartition(similarity, -20)[-20:]
        top_indices = top_indices[similarity[top_indices] > 0]  # Only non-zero similarities
        
        if len(top_indices) == 0:
            return jsonify([])
        
        # Sort by similarity score
        top_indices = top_indices[np.argsort(similarity[top_indices])[::-1]]
        
        results = books_df.iloc[top_indices].copy()
        return jsonify(results.head(10).to_dict('records'))
    
    except Exception as e:
        print(f"Search error: {e}")
        return jsonify({'error': 'Search failed'}), 500

@app.route('/api/recommendations', methods=['GET'])
def get_recommendations():
    """Get book recommendations based on collaborative filtering"""
    try:
        if not db.connect():
            return jsonify({'error': 'Database connection failed'}), 500
        
        # Simple recommendation: popular books that user hasn't rated
        query = """
            SELECT DISTINCT b.book_id, b.title, b.title_without_series, b.avg_rating, 
                   b.ratings_count, b.img, b.url
            FROM books b
            WHERE b.book_id NOT IN (
                SELECT DISTINCT book_id FROM liked_books WHERE user_id = %s
            )
            AND b.ratings_count > 100
            AND b.avg_rating > 4.0
            ORDER BY b.ratings_count DESC, b.avg_rating DESC
            LIMIT 20
        """
        
        recommendations = db.execute_query(query, ('-1',))
        return jsonify(recommendations or [])
    
    except Exception as e:
        print(f"Recommendations error: {e}")
        return jsonify({'error': 'Failed to load recommendations'}), 500

@app.route('/api/user-ratings', methods=['GET'])
def get_user_ratings():
    """Get user's book ratings"""
    try:
        if not db.connect():
            return jsonify({'error': 'Database connection failed'}), 500
        
        query = """
            SELECT lb.book_id, lb.title, lb.rating,
                   b.title_without_series, b.avg_rating, b.ratings_count, b.img, b.url
            FROM liked_books lb
            LEFT JOIN books b ON lb.book_id = b.book_id
            WHERE lb.user_id = %s
            ORDER BY lb.rating DESC
        """
        
        user_ratings = db.execute_query(query, ('-1',))
        return jsonify(user_ratings or [])
    
    except Exception as e:
        print(f"User ratings error: {e}")
        return jsonify({'error': 'Failed to load user ratings'}), 500

@app.route('/api/add-rating', methods=['POST'])
def add_rating():
    """Add a new book rating"""
    try:
        if not db.connect():
            return jsonify({'error': 'Database connection failed'}), 500
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
            
        book_id = data.get('book_id')
        rating = data.get('rating')
        title = data.get('title')
        
        if not all([book_id, rating, title]):
            return jsonify({'error': 'Missing required fields'}), 400
        
        try:
            rating = int(rating)
            if rating < 1 or rating > 5:
                return jsonify({'error': 'Rating must be between 1 and 5'}), 400
        except ValueError:
            return jsonify({'error': 'Invalid rating'}), 400
        
        # Check if rating already exists
        check_query = "SELECT id FROM liked_books WHERE user_id = %s AND book_id = %s"
        existing = db.execute_query(check_query, ('-1', book_id))
        
        if existing:
            # Update existing rating
            update_query = """
                UPDATE liked_books 
                SET rating = %s, title = %s
                WHERE user_id = %s AND book_id = %s
            """
            success = db.execute_query(update_query, (rating, title, '-1', book_id), fetch=False)
        else:
            # Insert new rating - using a simple ID generation
            import uuid
            new_id = str(uuid.uuid4())
            insert_query = """
                INSERT INTO liked_books (id, user_id, book_id, rating, title)
                VALUES (%s, %s, %s, %s, %s)
            """
            success = db.execute_query(insert_query, (new_id, '-1', book_id, rating, title), fetch=False)
        
        if success:
            return jsonify({'message': 'Rating saved successfully'})
        else:
            return jsonify({'error': 'Failed to save rating'}), 500
            
    except Exception as e:
        print(f"Add rating error: {e}")
        return jsonify({'error': 'Failed to add rating'}), 500

@app.route('/api/popular-books', methods=['GET'])
def get_popular_books():
    """Get popular books, joined with user ratings if available"""
    try:
        if not db.connect():
            return jsonify({'error': 'Database connection failed'}), 500

        query = """
            SELECT 
                b.book_id, 
                b.title, 
                b.title_without_series, 
                b.avg_rating, 
                b.ratings_count, 
                b.img, 
                b.url,
                lb.rating AS user_rating
            FROM books b
            LEFT JOIN liked_books lb 
                ON b.book_id = lb.book_id AND lb.user_id = %s
            WHERE b.ratings_count > 50
            ORDER BY 
                COALESCE(lb.rating, 0) DESC, 
                b.ratings_count DESC, 
                b.avg_rating DESC
            LIMIT 30
        """

        popular_books = db.execute_query(query, ('-1',))
        return jsonify(popular_books or [])

    except Exception as e:
        print(f"Popular books error: {e}")
        return jsonify({'error': 'Failed to load popular books'}), 500

@app.route('/api/book/<book_id>', methods=['GET'])
def get_book_details(book_id):
    """Get detailed information about a specific book"""
    try:
        if not db.connect():
            return jsonify({'error': 'Database connection failed'}), 500
        
        query = """
            SELECT b.*, a.name as author_name
            FROM books b
            LEFT JOIN authors a ON b.author_ids = a.id
            WHERE b.book_id = %s
        """
        
        book = db.execute_query(query, (book_id,))
        if not book:
            return jsonify({'error': 'Book not found'}), 404
        
        return jsonify(book[0])
    
    except Exception as e:
        print(f"Book details error: {e}")
        return jsonify({'error': 'Failed to load book details'}), 500

# Error handlers for better API responses
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({'error': 'Method not allowed'}), 405

if __name__ == '__main__':
    print("Starting Book Recommendation API...")
    print("Connecting to database...")
    
    if db.connect():
        print("✅ Database connected successfully!")
        print("Initializing search system...")
        initialize_search_system()
        print("✅ Search system initialized!")
        print("\n🚀 Starting Flask API server...")
        print("📡 API will be available at: http://localhost:5000")
        print("🔗 React app can connect to these endpoints:")
        print("   - GET  /api/health")
        print("   - GET  /api/search?q=query")
        print("   - GET  /api/popular-books")
        print("   - GET  /api/recommendations")
        print("   - GET  /api/user-ratings")
        print("   - POST /api/add-rating")
        print("   - GET  /api/book/<book_id>")
        print("\n⚡ Starting server...\n")
        
        app.run(debug=True, port=5000, host='0.0.0.0')
    else:
        print("❌ Failed to connect to database.")
        print("Please check your database configuration and ensure PostgreSQL is running.")