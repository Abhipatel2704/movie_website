# movie_search/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # Main pages
    path('', views.home, name='home'),
    path('movie/<str:imdb_id>/', views.movie_detail, name='movie_detail'),
    
    # API-like endpoints for AJAX
    path('search/', views.search, name='search'),
    path('suggestions/', views.search_suggestions, name='search_suggestions'),
    path('filter/', views.filter_movies, name='filter_movies'),

    # Authentication
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # User Profile and Favorites
    path('profile/', views.profile, name='profile'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('favorites/add/', views.add_to_favorites, name='add_to_favorites'),
    
    # Search History
    path('search-history/', views.search_history, name='search_history'),
    path('search-history/clear/', views.clear_search_history, name='clear_search_history'),
    
    # Watchlist management
    path('watchlist/create/', views.create_watchlist, name='create_watchlist'),
    path('watchlist/<int:watchlist_id>/', views.watchlist_detail, name='watchlist_detail'),
    path('watchlist/<int:watchlist_id>/edit/', views.edit_watchlist, name='edit_watchlist'),
    path('watchlist/<int:watchlist_id>/delete/', views.delete_watchlist, name='delete_watchlist'),
    path('watchlist/<int:watchlist_id>/add/<str:imdb_id>/', views.add_to_watchlist, name='add_to_watchlist'),
    path('watchlist/<int:watchlist_id>/remove/<str:imdb_id>/', views.remove_from_watchlist, name='remove_from_watchlist'),
    
    # Automatic watchlist generation
    path('watchlist/generate/', views.generate_watchlist, name='generate_watchlist'),
    path('watchlist/<int:watchlist_id>/suggestions/', views.get_watchlist_suggestions, name='get_watchlist_suggestions'),
    path('watchlist/<int:watchlist_id>/update-notes/<str:imdb_id>/', views.update_watchlist_item_notes, name='update_watchlist_item_notes'),
]
