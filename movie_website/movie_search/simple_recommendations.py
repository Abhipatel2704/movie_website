import requests
from django.conf import settings
from .models import SearchHistory
import logging

logger = logging.getLogger(__name__)

def get_simple_recommendations(request):
    """
    Keyword-based recommendations using the user's last 10 searches.
    - Uses recency weighting (newer searches count more).
    - Boosts exact-phrase matches in addition to individual keywords.
    - Returns up to 10 unique movies compatible with templates.
    """
    try:
        # Ensure session exists for anonymous users
        if not request.user.is_authenticated and not request.session.session_key:
            request.session.create()

        # 1) Get last 10 searches for the current identity
        if request.user.is_authenticated:
            searches_qs = SearchHistory.objects.filter(user=request.user).order_by('-timestamp')[:10]
        else:
            searches_qs = SearchHistory.objects.filter(session_key=request.session.session_key).order_by('-timestamp')[:10]

        searches = list(searches_qs)
        if not searches:
            return fetch_popular_movies()

        # 2) Build weighted keyword frequencies (more recent = higher weight)
        stopwords = {
            'the','a','an','and','of','in','on','to','for','by','at','with','from','is','are','was','were','be','as','it','that','this','those','these','you','your','my','our'
        }
        keyword_counts = {}
        phrases = []  # Keep full phrases to try exact searches

        for idx, sh in enumerate(searches):
            # Newest gets highest weight
            weight = len(searches) - idx
            q = (sh.query or '').strip().lower()
            if not q:
                continue
            phrases.append((q, weight))
            for word in q.split():
                w = word.strip()
                if len(w) <= 2 or w in stopwords:
                    continue
                keyword_counts[w] = keyword_counts.get(w, 0) + weight

        # Top 3 weighted keywords
        top_keywords = [k for k, _ in sorted(keyword_counts.items(), key=lambda x: x[1], reverse=True)[:3]]

        # 3) Fetch movies for exact phrases (most recent first), then keywords
        candidates = []

        # Phrase-based fetch (prioritize most recent phrases)
        for phrase, _ in phrases[:5]:  # limit to avoid excess API calls
            movies = fetch_movies_by_keyword(phrase)
            if movies and movies.get('Response') == 'True':
                candidates.extend(movies.get('Search', [])[:4])

        # Keyword-based fetch
        for kw in top_keywords:
            movies = fetch_movies_by_keyword(kw)
            if movies and movies.get('Response') == 'True':
                candidates.extend(movies.get('Search', [])[:5])

        # 4) Deduplicate preserving order and cap at 10
        seen = set()
        unique = []
        for m in candidates:
            mid = m.get('imdbID')
            if not mid or mid in seen:
                continue
            seen.add(mid)
            unique.append(m)
            if len(unique) >= 10:
                break

        # Fallback if nothing matched
        if not unique:
            return fetch_popular_movies()

        return unique

    except Exception as e:
        logger.error(f"Error in simple recommendations: {e}")
        return fetch_popular_movies()

def fetch_popular_movies():
    """Fetch popular movies as fallback."""
    try:
        # Popular movie keywords
        popular_keywords = ['popular', 'trending', 'top rated', 'blockbuster']
        all_movies = []
        
        for keyword in popular_keywords:
            movies = fetch_movies_by_keyword(keyword)
            if movies and movies.get('Response') == 'True':
                all_movies.extend(movies.get('Search', [])[:3])
        
        # Remove duplicates
        seen = set()
        unique_movies = []
        for movie in all_movies:
            if movie['imdbID'] not in seen:
                seen.add(movie['imdbID'])
                unique_movies.append(movie)
                if len(unique_movies) >= 10:
                    break
        
        return unique_movies
        
    except Exception as e:
        logger.error(f"Error fetching popular movies: {e}")
        return []

def fetch_movies_by_keyword(keyword):
    """Helper function to fetch movies from OMDB by keyword."""
    try:
        api_key = settings.OMDB_API_KEY
        url = f"http://www.omdbapi.com/?s={keyword}&apikey={api_key}&type=movie"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Error fetching movies for keyword '{keyword}': {e}")
        return {'Response': 'False', 'Error': str(e)}
