from django.contrib import admin

from .models import (
    SearchHistory,
    MovieCache,
    Favorite,
    UserProfile,
    Watchlist,
    WatchlistItem,
)


@admin.register(SearchHistory)
class SearchHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "session_key", "query", "timestamp")
    search_fields = ("query", "user__username", "session_key")
    list_filter = ("timestamp",)


@admin.register(MovieCache)
class MovieCacheAdmin(admin.ModelAdmin):
    list_display = ("imdb_id", "timestamp")
    search_fields = ("imdb_id",)
    readonly_fields = ("timestamp",)


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "imdb_id")
    search_fields = ("user__username", "imdb_id")


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "location", "created_at", "updated_at")
    search_fields = ("user__username", "location")
    readonly_fields = ("created_at", "updated_at")


class WatchlistItemInline(admin.TabularInline):
    model = WatchlistItem
    extra = 0
    fields = ("imdb_id", "added_at")
    readonly_fields = ("added_at",)


@admin.register(Watchlist)
class WatchlistAdmin(admin.ModelAdmin):
    list_display = ("user", "name", "is_public", "updated_at", "created_at")
    search_fields = ("user__username", "name")
    list_filter = ("is_public", "updated_at")
    inlines = [WatchlistItemInline]


@admin.register(WatchlistItem)
class WatchlistItemAdmin(admin.ModelAdmin):
    list_display = ("watchlist", "imdb_id", "added_at")
    search_fields = ("watchlist__name", "imdb_id")
    list_filter = ("added_at",)
