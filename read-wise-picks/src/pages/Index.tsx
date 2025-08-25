import { useState, useEffect } from "react";
import Navigation from "@/components/Navigation";
import SearchSection from "@/components/SearchSection";
import BookCard from "@/components/BookCard";
import { fetchRecommendedBooks, fetchPopularBooks, searchBooks, Book } from "@/data/books";

const Index = () => {
  const [searchResults, setSearchResults] = useState<Book[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [recommendedBooks, setRecommendedBooks] = useState<Book[]>([]);
  const [popularBooks, setPopularBooks] = useState<Book[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadInitialData = async () => {
      setLoading(true);
      const [recommended, popular] = await Promise.all([
        fetchRecommendedBooks(),
        fetchPopularBooks(),
      ]);
      setRecommendedBooks(recommended);
      setPopularBooks(popular);
      setLoading(false);
    };
    loadInitialData();
  }, []);

  const handleSearch = async (query: string) => {
    if (!query.trim()) {
      setIsSearching(false);
      setSearchResults([]);
      return;
    }
    setIsSearching(true);
    const results = await searchBooks(query);
    setSearchResults(results);
  };

  return (
    <div className="min-h-screen bg-background">
      <Navigation />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="pt-8 pb-12">
          <SearchSection onSearch={handleSearch} />
        </div>

        {isSearching ? (
          <section className="mb-12">
            <h2 className="text-2xl font-bold text-foreground mb-6">
              Search Results ({searchResults.length})
            </h2>
            {searchResults.length > 0 ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-6">
                {searchResults.map((book) => (
                  <BookCard key={book.id} book={book} />
                ))}
              </div>
            ) : (
              <div className="text-center py-12 bg-card rounded-xl border border-border">
                <p className="text-muted-foreground text-lg">
                  No books found.
                </p>
              </div>
            )}
          </section>
        ) : (
          <>
            {/* Recommended */}
            <section className="mb-12">
              <h2 className="text-2xl font-bold text-foreground mb-6">
                📚 Recommended for You
              </h2>
              {loading ? (
                <p className="text-muted-foreground text-center">Loading...</p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-6">
                  {recommendedBooks.map((book) => (
                    <BookCard key={book.id} book={book} />
                  ))}
                </div>
              )}
            </section>

            {/* Popular */}
            <section className="pb-12">
              <h2 className="text-2xl font-bold text-foreground mb-6">
                🔥 LIKED BOOKS
              </h2>
              {loading ? (
                <p className="text-muted-foreground text-center">Loading...</p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-6">
                  {popularBooks.map((book) => (
                    <BookCard key={book.id} book={book} />
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
};

export default Index;
