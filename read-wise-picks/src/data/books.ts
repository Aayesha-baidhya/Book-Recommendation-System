const API_BASE = 'http://localhost:5000/api';

export interface ApiBook {
  book_id: string;
  title: string;
  title_without_series?: string;
  img: string;
  avg_rating: number;
  ratings_count: number;
  url?: string;
  rating?: number; // For user rating
}

export interface Book {
  id: string;
  title: string;
  rating: number;
  ratingsCount: number;
  image: string;
  userRating?: number;
  url?: string;
}

const transformApiBook = (apiBook: ApiBook): Book => ({
  id: apiBook.book_id,
  title: apiBook.title_without_series || apiBook.title,
  rating: apiBook.avg_rating || 0,
  ratingsCount: apiBook.ratings_count || 0,
  image: apiBook.img || '/placeholder-book.jpg',
  userRating: apiBook.rating,
  url: apiBook.url,
});

export const apiCall = async <T>(endpoint: string, options: RequestInit = {}): Promise<T> => {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.error || `HTTP ${response.status}`);
  }
  const data = await response.json();
  if (data.error) throw new Error(data.error);
  return data;
};

export const fetchRecommendedBooks = async (): Promise<Book[]> => {
  try {
    const apiBooks = await apiCall<ApiBook[]>('/recommendations');
    return Array.isArray(apiBooks) ? apiBooks.map(transformApiBook) : [];
  } catch (e) {
    console.error(e);
    return [];
  }
};

export const fetchPopularBooks = async (): Promise<Book[]> => {
  try {
    const apiBooks = await apiCall<ApiBook[]>('/popular-books');
    return Array.isArray(apiBooks) ? apiBooks.map(transformApiBook) : [];
  } catch (e) {
    console.error(e);
    return [];
  }
};

export const searchBooks = async (query: string): Promise<Book[]> => {
  try {
    const apiBooks = await apiCall<ApiBook[]>(`/search?q=${encodeURIComponent(query)}`);
    return Array.isArray(apiBooks) ? apiBooks.map(transformApiBook) : [];
  } catch (e) {
    console.error(e);
    return [];
  }
};

export const addBookRating = async (
  bookId: string,
  title: string,
  rating: number
): Promise<{ success: boolean; message?: string }> => {
  try {
    const res = await apiCall<{ message: string }>('/add-rating', {
      method: 'POST',
      body: JSON.stringify({ book_id: bookId, title, rating }),
    });
    return { success: true, message: res.message };
  } catch (error) {
    console.error(error);
    return { success: false, message: error instanceof Error ? error.message : 'Failed' };
  }
};
