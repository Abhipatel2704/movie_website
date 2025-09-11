# movie_search/models.py
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import URLValidator

class SearchHistory(models.Model):
    """Stores user search queries for personalized recommendations."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    session_key = models.CharField(max_length=40, db_index=True, null=True, blank=True)
    query = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        user_identifier = self.user.username if self.user else self.session_key
        return f"{user_identifier}: {self.query}"

    class Meta:
        verbose_name_plural = "Search Histories"
        ordering = ['-timestamp']

class MovieCache(models.Model):
    """Caches OMDB API responses to avoid redundant calls."""
    imdb_id = models.CharField(max_length=20, primary_key=True)
    data = models.JSONField()
    timestamp = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.imdb_id

class Favorite(models.Model):
    """Stores a user's favorite movies."""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    imdb_id = models.CharField(max_length=20)
    movie_data = models.JSONField() # Store a snapshot of movie data for the profile page

    class Meta:
        # Ensure a user can only favorite a movie once
        unique_together = ('user', 'imdb_id')

    def __str__(self):
        return f"{self.user.username}'s favorite: {self.imdb_id}"

class UserProfile(models.Model):
    """Extended user profile with additional information."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    bio = models.TextField(max_length=500, blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    location = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"

    def get_favorite_genres_list(self):
        """Return favorite genres as a list."""
        return [genre.strip() for genre in self.favorite_genres.split(',') if genre.strip()]

class Watchlist(models.Model):
    """User-created watchlists with custom names."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='watchlists')
    name = models.CharField(max_length=100)
    description = models.TextField(max_length=500, blank=True)
    is_public = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'name')
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.user.username}'s {self.name}"

    def get_movie_count(self):
        """Return the number of movies in this watchlist."""
        return self.items.count()

class WatchlistItem(models.Model):
    """Individual movies within a watchlist."""
    watchlist = models.ForeignKey(Watchlist, on_delete=models.CASCADE, related_name='items')
    imdb_id = models.CharField(max_length=20)
    movie_data = models.JSONField()  # Store movie snapshot at time of addition
    added_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(max_length=500, blank=True)  # User notes about this movie

    class Meta:
        unique_together = ('watchlist', 'imdb_id')
        ordering = ['-added_at']

    def __str__(self):
        return f"{self.watchlist.name}: {self.imdb_id}"
