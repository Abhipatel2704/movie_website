$(document).ready(function() {
    // Filter elements
    const filterSection = $('#filter-section');
    const filterResultsContainer = $('#filter-results');
    const filterTitle = $('#filter-title');
    const applyFiltersBtn = $('#apply-filters');
    const clearFiltersBtn = $('#clear-filters');
    
    // Filter inputs
    const filterGenre = $('#filter-genre');
    const filterYearFrom = $('#filter-year-from');
    const filterYearTo = $('#filter-year-to');
    const filterRatingFrom = $('#filter-rating-from');
    const filterRatingTo = $('#filter-rating-to');
    const filterSortBy = $('#filter-sort-by');
    const filterSortOrder = $('#filter-sort-order');
    
    // Content sections
    const initialContent = $('#initial-content');
    const searchSection = $('#search-section');
    const recommendationsSection = $('#recommendations-section');
    const loadingSpinner = $('#loading-spinner');
    
    let filterDebounce;
    let isSearchMode = false;

    // Enhanced render function for movies
    function renderMovies(movies, container) {
        container.empty();
        if (!movies || movies.length === 0) {
            container.html(`
                <div class="col-12">
                    <div class="alert alert-info text-center">
                        <i class="bi bi-info-circle"></i> No movies found matching your criteria.
                    </div>
                </div>
            `);
            return;
        }
        
        movies.forEach(movie => {
            const rating = movie.imdbRating ? 
                `<span class="badge bg-warning text-dark ms-2">${movie.imdbRating}/10</span>` : '';
            const movieCard = `
                <div class="col-6 col-md-4 col-lg-3 col-xl-2">
                    <div class="card movie-card h-100 border-0 shadow-sm">
                        <a href="/movie/${movie.imdbID}/" class="text-decoration-none">
                            <img src="${movie.Poster !== 'N/A' ? movie.Poster : 'https://placehold.co/500x750/343a40/ffffff?text=No+Image'}" 
                                 class="card-img-top" alt="${movie.Title}">
                            <div class="card-body">
                                <h6 class="card-title text-white fw-bold">${movie.Title}</h6>
                                <p class="card-text text-muted">${movie.Year}</p>
                                ${rating}
                            </div>
                        </a>
                    </div>
                </div>
            `;
            container.append(movieCard);
        });
    }

    // Apply filters function
    function applyFilters() {
        const filters = {
            q: $('#search-input').val().trim(),
            genre: filterGenre.val(),
            year_from: filterYearFrom.val(),
            year_to: filterYearTo.val(),
            rating_from: filterRatingFrom.val(),
            rating_to: filterRatingTo.val(),
            sort_by: filterSortBy.val(),
            sort_order: filterSortOrder.val()
        };

        // Hide other sections
        initialContent.hide();
        searchSection.addClass('d-none');
        recommendationsSection.addClass('d-none');
        loadingSpinner.removeClass('d-none');
        filterSection.removeClass('d-none');

        $.ajax({
            url: '/filter/',
            method: 'GET',
            data: filters,
            success: function(data) {
                filterTitle.text(`Filtered Results (${data.total_results || 0} found)`);
                renderMovies(data.filtered_movies || [], filterResultsContainer);
                
                // Update URL with filters
                const url = new URL(window.location);
                Object.keys(filters).forEach(key => {
                    if (filters[key] && filters[key] !== 'all') {
                        url.searchParams.set(key, filters[key]);
                    } else {
                        url.searchParams.delete(key);
                    }
                });
                window.history.replaceState({}, '', url);
            },
            error: function(xhr, status, error) {
                console.error('Filter error:', error);
                filterResultsContainer.html(`
                    <div class="col-12">
                        <div class="alert alert-danger text-center">
                            <i class="bi bi-exclamation-triangle"></i> Error applying filters. Please try again.
                        </div>
                    </div>
                `);
            },
            complete: function() {
                loadingSpinner.addClass('d-none');
            }
        });
    }

    // Clear filters function
    function clearFilters() {
        filterGenre.val('all');
        filterYearFrom.val('');
        filterYearTo.val('');
        filterRatingFrom.val('');
        filterRatingTo.val('');
        filterSortBy.val('title');
        filterSortOrder.val('asc');
        
        // Clear URL parameters
        const url = new URL(window.location);
        ['genre', 'year_from', 'year_to', 'rating_from', 'rating_to', 'sort_by', 'sort_order'].forEach(param => {
            url.searchParams.delete(param);
        });
        window.history.replaceState({}, '', url);
        
        // Show initial content
        filterSection.addClass('d-none');
        initialContent.show();
        recommendationsSection.removeClass('d-none');
        isSearchMode = false;
    }

    // Event listeners
    applyFiltersBtn.on('click', applyFilters);
    clearFiltersBtn.on('click', clearFilters);

    // Auto-apply filters on change (with debounce)
    [filterGenre, filterYearFrom, filterYearTo, filterRatingFrom, filterRatingTo, filterSortBy, filterSortOrder].forEach(element => {
        element.on('change', function() {
            clearTimeout(filterDebounce);
            filterDebounce = setTimeout(applyFilters, 500);
        });
    });

    // Load filters from URL on page load
    function loadFiltersFromURL() {
        const urlParams = new URLSearchParams(window.location.search);
        
        if (urlParams.has('genre') || urlParams.has('year_from') || urlParams.has('rating_from')) {
            filterGenre.val(urlParams.get('genre') || 'all');
            filterYearFrom.val(urlParams.get('year_from') || '');
            filterYearTo.val(urlParams.get('year_to') || '');
            filterRatingFrom.val(urlParams.get('rating_from') || '');
            filterRatingTo.val(urlParams.get('rating_to') || '');
            filterSortBy.val(urlParams.get('sort_by') || 'title');
            filterSortOrder.val(urlParams.get('sort_order') || 'asc');
            
            applyFilters();
        }
    }

    // Initialize on page load
    loadFiltersFromURL();
});
