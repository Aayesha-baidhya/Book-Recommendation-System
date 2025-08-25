import { Star, Heart } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useState } from "react";
import { addBookRating, Book } from "@/data/books";
import { useToast } from "@/hooks/use-toast";

interface BookCardProps {
  book: Book;
}

const BookCard = ({ book }: BookCardProps) => {
  const [userRating, setUserRating] = useState(book.userRating || 0);
  const [isLiked, setIsLiked] = useState(false);
  const [isRating, setIsRating] = useState(false);
  const { toast } = useToast();

  const handleStarClick = (rating: number) => setUserRating(rating);

  const handleRateBook = async () => {
    if (userRating === 0) {
      toast({
        title: "Please select a rating",
        description: "Click on the stars to rate this book",
        variant: "destructive",
      });
      return;
    }

    setIsRating(true);
    try {
      const success = await addBookRating(book.id, book.title, userRating);
      if (success) {
        toast({
          title: "Rating saved!",
          description: `You rated "${book.title}" ${userRating} stars`,
        });
      } else {
        throw new Error("Failed to save rating");
      }
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to save your rating. Please try again.",
        variant: "destructive",
      });
    } finally {
      setIsRating(false);
    }
  };

  return (
    <a href={book.url} className="block">
  <Card className="group bg-card border-border shadow-book hover:shadow-hover transition-all duration-300 hover:-translate-y-1 overflow-hidden cursor-pointer">
    <div className="aspect-[3/4] overflow-hidden">
      <img
        src={book.image}
        alt={book.title}
        className="w-full h-full object-fit group-hover:scale-105 transition-transform duration-300"
        
      />
    </div>

    <div className="p-4">
      <h3 className="font-semibold text-foreground line-clamp-2 mb-3">
        {book.title}
      </h3>

      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center space-x-1">
          <Star className="h-4 w-4 fill-accent text-accent" />
          <span className="text-sm font-medium">{book.rating.toFixed(1)}</span>
          <span className="text-xs text-muted-foreground">
            ({book.ratingsCount.toLocaleString()})
          </span>
        </div>

        <Button
          variant="ghost"
          size="sm"
          className="h-8 w-8 p-0"
          onClick={(e) => {
            e.preventDefault(); // Prevent navigation when clicking the like button
            setIsLiked(!isLiked);
          }}
        >
          <Heart
            className={`h-4 w-4 transition-colors ${
              isLiked ? "fill-red-500 text-red-500" : "text-muted-foreground"
            }`}
          />
        </Button>
      </div>

      {/* Star Rating */}
      <div className="flex items-center space-x-1 mb-3">
        {[1, 2, 3, 4, 5].map((rating) => (
          <button
            key={rating}
            onClick={(e) => {
              e.preventDefault(); // Prevent navigation when clicking star rating
              handleStarClick(rating);
            }}
            className="group/star"
          >
            <Star
              className={`h-4 w-4 transition-colors group-hover/star:text-accent ${
                rating <= userRating
                  ? "fill-accent text-accent"
                  : "text-muted-foreground hover:text-accent"
              }`}
            />
          </button>
        ))}
      </div>

      <Button
        className="w-full bg-gradient-primary hover:opacity-90 transition-opacity"
        size="sm"
        onClick={(e) => {
          e.preventDefault(); // Prevent navigation on button click
          handleRateBook();
        }}
        disabled={isRating}
      >
        {isRating ? "Saving..." : userRating > 0 ? "Update Rating" : "Rate This Book"}
      </Button>
    </div>
  </Card>
</a>

  );
};

export default BookCard;
