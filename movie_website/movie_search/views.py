
import requests
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from .models import MovieCache, SearchHistory, Favorite, Watchlist, WatchlistItem, UserProfile
from .recommendations import get_recommendations
from .forms import UserRegistrationForm, LoginForm, UserProfileForm, WatchlistForm
from datetime import timedelta
from django.utils import timezone
import logging
from django.views.decorators.http import require_http_methods

# Configure logging
logger = logging.getLogger(__name__)

def get_session_key(request):
    """Ensures the user has a session key."""
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key

def fetch_from_omdb(params):
    """Fetches data from OMDB API, with database caching."""
    imdb_id = params.get('i')
    if imdb_id:
        cache_duration = timedelta(days=7)
        cached_movie = MovieCache.objects.filter(imdb_id=imdb_id, timestamp__gte=timezone.now() - cache_duration).first()
        if cached_movie:
            logger.info(f"Cache hit for IMDb ID: {imdb_id}")
            return cached_movie.data

    api_key = settings.OMDB_API_KEY
    base_url = f"http://www.omdbapi.com/?apikey={api_key}"
    try:
        response = requests.get(base_url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        if imdb_id and data.get('Response') == 'True':
            MovieCache.objects.update_or_create(imdb_id=imdb_id, defaults={'data': data})
            logger.info(f"Cached data for IMDb ID: {imdb_id}")
        return data
    except requests.RequestException as e:
        logger.error(f"API request failed: {e}")
        return {'Response': 'False', 'Error': str(e)}

def home(request):
    """Renders the home page, using session caching for performance."""
    # Force refresh categories on every visit to ensure new content
    # Remove the session cache to always show fresh categories
    request.session.pop('home_categories', None)
    
    logger.info("Fetching fresh categories from API.")
    categories = {
        '🔥 Trending Now': fetch_from_omdb({'s': 'marvel', 'type': 'movie'}),
        '🎬 Popular Movies': fetch_from_omdb({'s': 'star wars', 'type': 'movie'}),
        '⚡ Action Packed': fetch_from_omdb({'s': 'mission impossible', 'type': 'movie'}),
        '😂 Comedy Hits': fetch_from_omdb({'s': 'deadpool', 'type': 'movie'}),
        '🎭 Drama Masterpieces': fetch_from_omdb({'s': 'godfather', 'type': 'movie'}),
        '👻 Horror Thrills': fetch_from_omdb({'s': 'conjuring', 'type': 'movie'}),
        '🚀 Sci-Fi Adventures': fetch_from_omdb({'s': 'interstellar', 'type': 'movie'}),
        '❤️ Romance Stories': fetch_from_omdb({'s': 'titanic', 'type': 'movie'}),
        '🏆 Top Rated': fetch_from_omdb({'s': 'shawshank redemption', 'type': 'movie'}),
        '🆕 New Releases': fetch_from_omdb({'s': 'barbie', 'type': 'movie'}),
    }

    recommendations = get_recommendations(request)
    context = {'categories': categories, 'recommendations': recommendations}
    return render(request, 'movie_search/home.html', context)

def search(request):
    """Handles movie search requests via AJAX, returning only search results."""
    query = request.GET.get('q', '').strip()
    if not query:
        return JsonResponse({'Error': 'Query parameter is missing.'}, status=400)

    if request.user.is_authenticated:
        SearchHistory.objects.create(user=request.user, query=query)
    else:
        session_key = get_session_key(request)
        SearchHistory.objects.create(session_key=session_key, query=query)

    search_data = fetch_from_omdb({'s': query, 'type': 'movie'})
    
    # Return only search results, no recommendations during active search
    return JsonResponse({
        'search_results': search_data
    })

def movie_detail(request, imdb_id):
    """Renders the detailed view for a single movie."""
    movie_data = fetch_from_omdb({'i': imdb_id, 'plot': 'full'})

    if movie_data.get('Response') == 'False':
        return render(request, 'movie_search/movie_detail.html', {'error': movie_data.get('Error')})

    if movie_data.get('Genre') and isinstance(movie_data.get('Genre'), str):
        movie_data['genre_list'] = [genre.strip() for genre in movie_data['Genre'].split(',')]

    is_favorite = False
    if request.user.is_authenticated:
        is_favorite = Favorite.objects.filter(user=request.user, imdb_id=imdb_id).exists()

    related_movies = []
    try:
        if movie_data.get('genre_list'):
            genre = movie_data['genre_list'][0]
            related_data = fetch_from_omdb({'s': genre, 'type': 'movie'})
            if related_data.get('Response') == 'True':
                related_movies = {m['imdbID']: m for m in related_data.get('Search', []) if m['imdbID'] != imdb_id}
                logger.info(f"Related movies fetched: {related_movies}")
                related_movies = list(related_movies.values())[:10]
    except Exception as e:
        logger.error(f"Could not fetch related movies: {e}")
    
    # Fetch trailer from YouTube
    from .services.youtube_service import YouTubeService
    youtube_service = YouTubeService('Enter you api key')
    trailer = youtube_service.get_best_trailer(
        movie_data.get('Title', ''), 
        movie_data.get('Year', '')
    )
    
    context = {
        'movie': movie_data,
        'related_movies': related_movies,
        'is_favorite': is_favorite,
        'trailer': trailer,
    }
    return render(request, 'movie_search/movie_detail.html', context)

def search_suggestions(request):
    """Provides live search suggestions."""
    query = request.GET.get('q', '').strip()
    if len(query) < 3:
        return JsonResponse({'Search': []})
    data = fetch_from_omdb({'s': query, 'type': 'movie'})
    return JsonResponse(data)

def filter_movies(request):
    """Handles movie filtering and sorting requests."""
    query = request.GET.get('q', '').strip()
    genre = request.GET.get('genre', '').strip()
    year_from = request.GET.get('year_from', '').strip()
    year_to = request.GET.get('year_to', '').strip()
    rating_from = request.GET.get('rating_from', '').strip()
    rating_to = request.GET.get('rating_to', '').strip()
    sort_by = request.GET.get('sort_by', 'title').strip()
    sort_order = request.GET.get('sort_order', 'asc').strip()
    
    # Build search query
    search_params = {'type': 'movie'}
    
    # Use query first, then genre if no query
    if query:
        search_params['s'] = query
    elif genre and genre != 'all':
        search_params['s'] = genre
    
    # Fetch movies from OMDB
    movies_data = fetch_from_omdb(search_params)
    
    if movies_data.get('Response') != 'True':
        return JsonResponse({
            'filtered_movies': [],
            'total_results': 0,
            'error': movies_data.get('Error', 'No results found'),
            'filters_applied': {
                'query': query,
                'genre': genre,
                'year_from': year_from,
                'year_to': year_to,
                'rating_from': rating_from,
                'rating_to': rating_to,
                'sort_by': sort_by,
                'sort_order': sort_order
            }
        })
    
    movies = movies_data.get('Search', [])
    
    # Filter by year range
    if year_from or year_to:
        filtered_movies = []
        for movie in movies:
            try:
                year_str = movie.get('Year', '0')
                # Handle year ranges like "2019–2020"
                year = int(year_str.split('–')[0])
                if year_from and year < int(year_from):
                    continue
                if year_to and year > int(year_to):
                    continue
                filtered_movies.append(movie)
            except (ValueError, IndexError):
                continue
        movies = filtered_movies
    
    # Get detailed data for rating filtering (only if needed)
    if rating_from or rating_to:
        filtered_movies = []
        rating_filtered_count = 0
        
        for movie in movies:
            try:
                detailed_data = fetch_from_omdb({'i': movie['imdbID']})
                if detailed_data.get('Response') == 'True':
                    rating_str = detailed_data.get('imdbRating', '0')
                    if rating_str and rating_str != 'N/A':
                        rating = float(rating_str)
                        if rating_from and rating < float(rating_from):
                            continue
                        if rating_to and rating > float(rating_to):
                            continue
                        # Add rating to movie data
                        movie['imdbRating'] = rating
                        filtered_movies.append(movie)
                        rating_filtered_count += 1
                    else:
                        # Include movies without ratings
                        filtered_movies.append(movie)
                else:
                    # Include movies if detailed fetch fails
                    filtered_movies.append(movie)
            except (ValueError, TypeError):
                # Include movies on any error
                filtered_movies.append(movie)
        
        movies = filtered_movies
    
    # Sort movies
    def get_sort_key(movie):
        if sort_by == 'title':
            return movie.get('Title', '').lower()
        elif sort_by == 'year':
            try:
                year_str = movie.get('Year', '0')
                return int(year_str.split('–')[0])
            except (ValueError, IndexError):
                return 0
        elif sort_by == 'rating':
            return float(movie.get('imdbRating', 0))
        return movie.get('Title', '').lower()
    
    try:
        movies.sort(key=get_sort_key, reverse=(sort_order == 'desc'))
    except Exception as e:
        logger.error(f"Error sorting movies: {e}")
    
    return JsonResponse({
        'filtered_movies': movies,
        'total_results': len(movies),
        'filters_applied': {
            'query': query,
            'genre': genre,
            'year_from': year_from,
            'year_to': year_to,
            'rating_from': rating_from,
            'rating_to': rating_to,
            'sort_by': sort_by,
            'sort_order': sort_order
        }
    })

# --- Authentication Views ---

def register(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            new_user = form.save(commit=False)
            new_user.set_password(form.cleaned_data['password'])
            new_user.save()
            login(request, new_user)
            return redirect('home')
    else:
        form = UserRegistrationForm()
    return render(request, 'movie_search/register.html', {'form': form})

def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                return redirect('home')
    else:
        form = LoginForm()
    return render(request, 'movie_search/login.html', {'form': form})

@login_required
def logout_view(request):
    # Clear the session cache on logout
    request.session.pop('home_categories', None)
    logout(request)
    return redirect('home')

# --- Profile and Favorites Views ---

@login_required
def profile(request):
    """Displays the user's profile, favorites, and watchlists."""
    favorites = Favorite.objects.filter(user=request.user).order_by('-id')
    watchlists = Watchlist.objects.filter(user=request.user).order_by('-updated_at')
    
    # Create user profile if it doesn't exist
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)
    
    context = {
        'favorites': favorites,
        'watchlists': watchlists,
        'profile': profile,
    }
    return render(request, 'movie_search/profile.html', context)

@login_required
def edit_profile(request):
    """Allows users to edit their profile information."""
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)
    
    if request.method == 'POST':
        # Include request.FILES to handle avatar uploads, and pass user for name fields
        form = UserProfileForm(request.POST, request.FILES, instance=profile, user=request.user)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        # Initialize with current user to prefill first/last name
        form = UserProfileForm(instance=profile, user=request.user)
    
    return render(request, 'movie_search/edit_profile.html', {'form': form})

@login_required
def add_to_favorites(request):
    """Adds or removes a movie from a user's favorites via AJAX."""
    if request.method == 'POST':
        imdb_id = request.POST.get('imdb_id')
        if not imdb_id:
            return JsonResponse({'status': 'error', 'message': 'IMDb ID is required.'}, status=400)

        try:
            favorite, created = Favorite.objects.get_or_create(
                user=request.user,
                imdb_id=imdb_id,
                # Fetch and store movie data only on creation
                defaults={'movie_data': fetch_from_omdb({'i': imdb_id})}
            )
            if not created:
                # If it already existed, delete it
                favorite.delete()
                return JsonResponse({'status': 'removed', 'message': 'Removed from favorites.'})
            else:
                return JsonResponse({'status': 'added', 'message': 'Added to favorites.'})
        except Exception as e:
            logger.error(f"Error managing favorites for user {request.user.id}: {e}")
            return JsonResponse({'status': 'error', 'message': 'An error occurred.'}, status=500)

    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'}, status=405)

# --- Watchlist Views ---

@login_required
def create_watchlist(request):
    """Create a new watchlist."""
    if request.method == 'POST':
        form = WatchlistForm(request.POST)
        if form.is_valid():
            watchlist = form.save(commit=False)
            watchlist.user = request.user
            watchlist.save()
            return redirect('watchlist_detail', watchlist_id=watchlist.id)
    else:
        form = WatchlistForm()
    
    return render(request, 'movie_search/create_watchlist.html', {'form': form})

@login_required
def watchlist_detail(request, watchlist_id):
    """Display a specific watchlist with its movies."""
    watchlist = get_object_or_404(Watchlist, id=watchlist_id, user=request.user)
    items = watchlist.items.all()
    
    context = {
        'watchlist': watchlist,
        'items': items,
    }
    return render(request, 'movie_search/watchlist_detail.html', context)

@login_required
def edit_watchlist(request, watchlist_id):
    """Edit an existing watchlist."""
    watchlist = get_object_or_404(Watchlist, id=watchlist_id, user=request.user)
    
    if request.method == 'POST':
        form = WatchlistForm(request.POST, instance=watchlist)
        if form.is_valid():
            form.save()
            return redirect('watchlist_detail', watchlist_id=watchlist.id)
    else:
        form = WatchlistForm(instance=watchlist)
    
    return render(request, 'movie_search/edit_watchlist.html', {'form': form, 'watchlist': watchlist})

@login_required
def delete_watchlist(request, watchlist_id):
    """Delete a watchlist."""
    watchlist = get_object_or_404(Watchlist, id=watchlist_id, user=request.user)
    
    if request.method == 'POST':
        watchlist.delete()
        return redirect('profile')
    
    return render(request, 'movie_search/delete_watchlist.html', {'watchlist': watchlist})

@login_required
def add_to_watchlist(request, watchlist_id, imdb_id):
    """Add a movie to a watchlist."""
    watchlist = get_object_or_404(Watchlist, id=watchlist_id, user=request.user)
    
    # Check if movie already exists in watchlist
    if not WatchlistItem.objects.filter(watchlist=watchlist, imdb_id=imdb_id).exists():
        movie_data = fetch_from_omdb({'i': imdb_id})
        if movie_data.get('Response') == 'True':
            WatchlistItem.objects.create(
                watchlist=watchlist,
                imdb_id=imdb_id,
                movie_data=movie_data
            )
    
    return redirect('watchlist_detail', watchlist_id=watchlist_id)

@login_required
@require_http_methods(["POST"]) 
def remove_from_watchlist(request, watchlist_id, imdb_id):
    """Remove a movie from a watchlist."""
    watchlist = get_object_or_404(Watchlist, id=watchlist_id, user=request.user)
    deleted, _ = WatchlistItem.objects.filter(watchlist=watchlist, imdb_id=imdb_id).delete()

    # If AJAX request, return JSON
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'status': 'success' if deleted else 'not_found',
            'deleted': bool(deleted),
            'watchlist_id': watchlist_id,
            'imdb_id': imdb_id,
            'remaining_count': watchlist.items.count()
        })

    return redirect('watchlist_detail', watchlist_id=watchlist_id)

# --- Automatic Watchlist Generation ---

@login_required
def generate_watchlist(request):
    """Automatically generate watchlists based on user preferences and history."""
    if request.method == 'POST':
        watchlist_type = request.POST.get('type', 'genre')
        
        try:
            profile = request.user.profile
        except UserProfile.DoesNotExist:
            profile = UserProfile.objects.create(user=request.user)
        
        if watchlist_type == 'genre':
            return _generate_genre_watchlist(request, profile)
        elif watchlist_type == 'recommendations':
            return _generate_recommendations_watchlist(request, profile)
        elif watchlist_type == 'favorites':
            return _generate_favorites_watchlist(request)
        
        return JsonResponse({'status': 'error', 'message': 'Invalid watchlist type'})
    
    return JsonResponse({'status': 'error', 'message': 'Invalid request method'})

def _generate_genre_watchlist(request, profile):
    """Generate watchlists based on user's favorite genres."""
    genres = profile.get_favorite_genres_list()
    created_watchlists = []
    
    for genre in genres[:3]:  # Limit to 3 genres to avoid spam
        genre = genre.strip()
        if not genre:
            continue
            
        watchlist_name = f"My {genre} Movies"
        
        # Check if watchlist already exists
        if Watchlist.objects.filter(user=request.user, name=watchlist_name).exists():
            continue
        
        # Create watchlist
        watchlist = Watchlist.objects.create(
            user=request.user,
            name=watchlist_name,
            description=f"Automatically generated watchlist for {genre} movies",
            is_public=False
        )
        
        # Add movies to watchlist
        movies_data = fetch_from_omdb({'s': genre, 'type': 'movie'})
        if movies_data.get('Response') == 'True':
            movies = movies_data.get('Search', [])[:10]  # Limit to 10 movies
            for movie in movies:
                WatchlistItem.objects.create(
                    watchlist=watchlist,
                    imdb_id=movie['imdbID'],
                    movie_data=movie
                )
        
        created_watchlists.append(watchlist.name)
    
    if created_watchlists:
        return JsonResponse({
            'status': 'success', 
            'message': f'Created {len(created_watchlists)} genre-based watchlists',
            'watchlists': created_watchlists
        })
    else:
        return JsonResponse({
            'status': 'info', 
            'message': 'No new genre-based watchlists were created'
        })

def _generate_recommendations_watchlist(request, profile):
    """Generate a watchlist based on recommendations."""
    recommendations = get_recommendations(request)
    if not recommendations or recommendations.get('Response') != 'True':
        return JsonResponse({
            'status': 'error', 
            'message': 'No recommendations available'
        })
    
    watchlist_name = "Recommended for You"
    
    # Check if watchlist already exists
    if Watchlist.objects.filter(user=request.user, name=watchlist_name).exists():
        return JsonResponse({
            'status': 'info', 
            'message': 'Recommendations watchlist already exists'
        })
    
    # Create watchlist
    watchlist = Watchlist.objects.create(
        user=request.user,
        name=watchlist_name,
        description="Movies recommended based on your viewing history",
        is_public=False
    )
    
    # Add recommended movies
    movies = recommendations.get('Search', [])[:15]  # Limit to 15 movies
    for movie in movies:
        WatchlistItem.objects.create(
            watchlist=watchlist,
            imdb_id=movie['imdbID'],
            movie_data=movie
        )
    
    return JsonResponse({
        'status': 'success', 
        'message': 'Created recommendations watchlist',
        'watchlist_id': watchlist.id
    })

def _generate_favorites_watchlist(request):
    """Generate a watchlist from user's favorite movies."""
    favorites = Favorite.objects.filter(user=request.user)
    if not favorites.exists():
        return JsonResponse({
            'status': 'error', 
            'message': 'No favorites found'
        })
    
    watchlist_name = "My Favorites Collection"
    
    # Check if watchlist already exists
    if Watchlist.objects.filter(user=request.user, name=watchlist_name).exists():
        return JsonResponse({
            'status': 'info', 
            'message': 'Favorites watchlist already exists'
        })
    
    # Create watchlist
    watchlist = Watchlist.objects.create(
        user=request.user,
        name=watchlist_name,
        description="A collection of all your favorite movies",
        is_public=False
    )
    
    # Add favorite movies
    for favorite in favorites:
        WatchlistItem.objects.create(
            watchlist=watchlist,
            imdb_id=favorite.imdb_id,
            movie_data=favorite.movie_data
        )
    
    return JsonResponse({
        'status': 'success', 
        'message': 'Created favorites watchlist',
        'watchlist_id': watchlist.id
    })

@login_required
def update_watchlist_item_notes(request, watchlist_id, imdb_id):
    """Update notes for a watchlist item."""
    watchlist = get_object_or_404(Watchlist, id=watchlist_id, user=request.user)
    item = get_object_or_404(WatchlistItem, watchlist=watchlist, imdb_id=imdb_id)
    
    if request.method == 'POST':
        notes = request.POST.get('notes', '')
        item.notes = notes
        item.save()
        return JsonResponse({'status': 'success', 'message': 'Notes updated'})
    
    return JsonResponse({'status': 'error', 'message': 'Invalid request method'})

@login_required
def get_watchlist_suggestions(request, watchlist_id):
    """Get movie suggestions for a specific watchlist based on its content."""
    watchlist = get_object_or_404(Watchlist, id=watchlist_id, user=request.user)
    items = watchlist.items.all()
    
    if not items:
        return JsonResponse({'suggestions': []})
    
    # Get genres from existing movies
    genres = set()
    for item in items:
        if item.movie_data.get('Genre'):
            movie_genres = [g.strip() for g in item.movie_data['Genre'].split(',')]
            genres.update(movie_genres)
    
    suggestions = []
    for genre in list(genres)[:3]:  # Limit to 3 genres
        movies_data = fetch_from_omdb({'s': genre, 'type': 'movie'})
        if movies_data.get('Response') == 'True':
            for movie in movies_data.get('Search', []):
                # Skip if already in watchlist
                if not items.filter(imdb_id=movie['imdbID']).exists():
                    suggestions.append(movie)
    
    # Limit suggestions
    suggestions = suggestions[:10]
    
    return JsonResponse({'suggestions': suggestions})

@login_required
def search_history(request):
    """Display user's search history with pagination."""
    if request.user.is_authenticated:
        search_history = SearchHistory.objects.filter(user=request.user)
    else:
        session_key = get_session_key(request)
        search_history = SearchHistory.objects.filter(session_key=session_key)
    
    # Paginate results
    paginator = Paginator(search_history, 20)  # Show 20 searches per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'search_history': page_obj,
        'is_paginated': paginator.num_pages > 1,
        'page_obj': page_obj,
    }
    return render(request, 'movie_search/search_history.html', context)

@login_required
def clear_search_history(request):
    """Clear all search history for the current user."""
    if request.method == 'POST':
        if request.user.is_authenticated:
            SearchHistory.objects.filter(user=request.user).delete()
        else:
            session_key = get_session_key(request)
            SearchHistory.objects.filter(session_key=session_key).delete()
        
        return JsonResponse({'status': 'success', 'message': 'Search history cleared successfully'})
    
    return JsonResponse({'status': 'error', 'message': 'Invalid request method'}, status=405)
