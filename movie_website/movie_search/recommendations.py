from .simple_recommendations import get_simple_recommendations

def get_recommendations(request):
    """
    Wrapper function that uses simple keyword-based recommendations.
    This replaces any ML-based recommendation system.
    """
    return get_simple_recommendations(request)
