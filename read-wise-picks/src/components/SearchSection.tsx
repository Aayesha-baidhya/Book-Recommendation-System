import { Search, BookOpen } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { useState } from "react";
import heroImage from "@/assets/hero-books.jpg";

interface SearchSectionProps {
  onSearch: (query: string) => void;
}

const SearchSection = ({ onSearch }: SearchSectionProps) => {
  const [searchQuery, setSearchQuery] = useState("");

  const handleSearch = () => {
    onSearch(searchQuery);
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSearch();
    }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setSearchQuery(value);
    
    // Search as user types
    if (value.trim()) {
      onSearch(value);
    } else {
      onSearch("");
    }
  };

  return (
    <div className="relative overflow-hidden bg-gradient-secondary rounded-2xl shadow-elegant">
      {/* Hero Background */}
      <div 
        className="absolute inset-0 bg-cover bg-center opacity-10"
        style={{ backgroundImage: `url(${heroImage})` }}
      />
      
      <div className="relative z-10 px-8 py-16 text-center">
        <div className="max-w-3xl mx-auto">
          <div className="flex items-center justify-center mb-6">
            <BookOpen className="h-12 w-12 text-primary mr-3" />
            <h1 className="text-4xl md:text-5xl font-bold bg-gradient-primary bg-clip-text text-transparent">
              Discover Your Next Favorite Book
            </h1>
          </div>
          
          <p className="text-lg text-muted-foreground mb-8 max-w-2xl mx-auto">
            Explore thousands of books, get personalized recommendations, and connect with fellow readers.
          </p>

          {/* Search Bar */}
          <div className="relative max-w-2xl mx-auto">
            <div className="flex items-center space-x-2 bg-background rounded-full border border-border shadow-book p-2">
              <Search className="h-5 w-5 text-muted-foreground ml-4" />
              <Input
                type="text"
                placeholder="Search for books, authors, or genres..."
                value={searchQuery}
                onChange={handleInputChange}
                onKeyPress={handleKeyPress}
                className="flex-1 border-0 bg-transparent focus-visible:ring-0 focus-visible:ring-offset-0 text-lg placeholder:text-muted-foreground"
              />
              <Button 
                onClick={handleSearch}
                className="bg-gradient-primary hover:opacity-90 transition-opacity rounded-full px-6"
              >
                Search
              </Button>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-2 text-sm text-muted-foreground">
            <span>Popular searches:</span>
            {["Romance", "Mystery", "Fantasy", "Self-Help"].map((genre) => (
              <button
                key={genre}
                onClick={() => {
                  setSearchQuery(genre);
                  onSearch(genre);
                }}
                className="px-3 py-1 bg-background/50 rounded-full hover:bg-background/70 transition-colors"
              >
                {genre}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default SearchSection;