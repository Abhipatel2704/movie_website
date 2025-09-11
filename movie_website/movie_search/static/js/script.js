$(document).ready(function() {
    // CSRF helper from Django docs
    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                // Does this cookie string begin with the name we want?
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
    const csrfCookie = getCookie('csrftoken');
    const searchInput = $('#search-input');
    const suggestionsBox = $('#suggestions-box');
    const loadingSpinner = $('#loading-spinner');
    
    const initialContent = $('#initial-content');
    const searchSection = $('#search-section');
    const searchResultsContainer = $('#search-results');
    const searchTitle = $('#search-title');
    const recommendationsSection = $('#recommendations-section');
    const recommendationsContainer = $('#recommendations-results');

    let suggestionDebounce;

    function renderMovies(movies, container) {
        container.empty();
        if (!movies || movies.length === 0) return;
        movies.forEach(movie => {
            const movieCard = `
                <div class="col-6 col-md-4 col-lg-3 col-xl-2">
                    <div class="card movie-card h-100 border-0 shadow-sm">
                        <a href="/movie/${movie.imdbID}/" class="text-decoration-none">
                            <img src="${movie.Poster !== 'N/A' ? movie.Poster : 'https://placehold.co/500x750/343a40/ffffff?text=No+Image'}" class="card-img-top" alt="${movie.Title}">
                            <div class="card-body">
                                <h6 class="card-title text-white fw-bold">${movie.Title}</h6>
                                <p class="card-text text-muted">${movie.Year}</p>
                            </div>
                        </a>
                    </div>
                </div>
            `;
            container.append(movieCard);
        });
    }

    $('#search-form').on('submit', function(e) {
        e.preventDefault();
        const query = searchInput.val().trim();
        if (!query) return;

        initialContent.hide();
        searchSection.addClass('d-none');
        recommendationsSection.addClass('d-none');
        loadingSpinner.removeClass('d-none');
        
        suggestionsBox.hide().empty();
        searchResultsContainer.empty();

        $.ajax({
            url: '/search/',
            data: { 'q': query },
            success: function(data) {
                if (data.search_results && data.search_results.Response === 'True') {
                    renderMovies(data.search_results.Search, searchResultsContainer);
                    searchTitle.text(`Results for "${query}"`);
                } else {
                    const errorMsg = data.search_results.Error || "No movies found.";
                    searchResultsContainer.html(`<div class="col-12"><div class="alert alert-warning text-center">${errorMsg}</div></div>`);
                }
                searchSection.removeClass('d-none');
            },
            error: function() {
                searchResultsContainer.html('<div class="col-12"><div class="alert alert-danger text-center">An error occurred.</div></div>');
                searchSection.removeClass('d-none');
            },
            complete: function() {
                loadingSpinner.addClass('d-none');
            }
        });
    });

    searchInput.on('keyup', function() {
        const query = $(this).val().trim();
        clearTimeout(suggestionDebounce);
        if (query.length < 3) {
            suggestionsBox.hide().empty();
            return;
        }
        suggestionDebounce = setTimeout(() => {
            $.ajax({
                url: '/suggestions/',
                data: { 'q': query },
                success: function(data) {
                    suggestionsBox.empty().show();
                    if (data.Response === 'True' && data.Search) {
                        data.Search.slice(0, 5).forEach(movie => {
                            const suggestionItem = `<a href="#" class="list-group-item list-group-item-action suggestion-item" data-title="${movie.Title}">${movie.Title} (${movie.Year})</a>`;
                            suggestionsBox.append(suggestionItem);
                        });
                    }
                }
            });
        }, 300);
    });

    $(document).on('click', '.suggestion-item', function(e) {
        e.preventDefault();
        const title = $(this).data('title');
        searchInput.val(title);
        suggestionsBox.hide().empty();
        $('#search-form').submit();
    });

    $(document).on('click', function(e) {
        if (!$(e.target).closest('#search-form').length) {
            suggestionsBox.hide();
        }
    });

    // --- FAVORITES SCRIPT (CORRECTED) ---
    $('#favorite-btn').on('click', function() {
        const button = $(this);
        const imdbId = button.data('imdb-id');
        // This now correctly finds the token from the template
        const csrfToken = $('input[name="csrfmiddlewaretoken"]').val();
        console.log('CSRF Token:', csrfToken); // Debugging line

        $.ajax({
            url: '/favorites/add/',
            method: 'POST',
            data: {
                'imdb_id': imdbId,
                'csrfmiddlewaretoken': csrfToken
            },
            success: function(response) {
                if (response.status === 'added') {
                    button.removeClass('btn-outline-danger').addClass('btn-danger');
                    button.html('<i class="bi bi-heart-fill"></i> Favorited');
                } else if (response.status === 'removed') {
                    button.removeClass('btn-danger').addClass('btn-outline-danger');
                    button.html('<i class="bi bi-heart"></i> Favorite');
                }
            },
            error: function() {
                alert('An error occurred. Please try again.');
            }
        });
    });

    // --- WATCHLIST REMOVE (AJAX) ---
    $(document).on('submit', '.remove-watchlist-item', function(e) {
        e.preventDefault();
        const form = $(this);
        const action = form.attr('action');
        const csrfToken = form.find('input[name="csrfmiddlewaretoken"]').val() || csrfCookie;
        const cardImdbId = form.data('imdb-id');

        $.ajax({
            url: action,
            method: 'POST',
            data: { 'csrfmiddlewaretoken': csrfToken },
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': csrfToken
            },
            success: function(resp) {
                if (resp && (resp.status === 'success' || resp.deleted)) {
                    // Remove the movie card
                    const cardId = `#wl-card-${resp.imdb_id || cardImdbId}`;
                    $(cardId).remove();

                    // Update the movie count
                    const countEl = $('#movie-count');
                    if (countEl.length) {
                        const newCount = parseInt(countEl.text(), 10) - 1;
                        countEl.text(Math.max(newCount, 0));
                    }
                } else {
                    // Fallback to full reload if server didn't return JSON success
                    window.location.reload();
                }
            },
            error: function() {
                // Fallback: submit normally on error
                console.error('Remove request failed, falling back to normal submit.');
                form.off('submit');
                form.trigger('submit');
            }
        });
    });
});
