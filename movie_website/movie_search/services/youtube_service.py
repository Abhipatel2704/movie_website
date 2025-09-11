import requests
import logging

logger = logging.getLogger(__name__)

class YouTubeService:
    """Service class for interacting with YouTube API"""
    
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = 'https://www.googleapis.com/youtube/v3'
        
    def search_trailers(self, title, year=None, max_results=3):
        """Search for movie trailers on YouTube"""
        query = f"{title} official trailer"
        if year:
            query += f" {year}"
            
        params = {
            'part': 'snippet',
            'q': query,
            'type': 'video',
            'maxResults': max_results,
            'order': 'relevance',
            'key': self.api_key
        }
        
        try:
            response = requests.get(f"{self.base_url}/search", params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            trailers = []
            for item in data.get('items', []):
                video_id = item['id']['videoId']
                trailers.append({
                    'video_id': video_id,
                    'title': item['snippet']['title'],
                    'description': item['snippet']['description'],
                    'thumbnail': item['snippet']['thumbnails']['high']['url'],
                    'embed_url': f"https://www.youtube.com/embed/{video_id}"
                })
            return trailers
        except requests.RequestException as e:
            logger.error(f"YouTube API request failed: {e}")
            return []
    
    def get_best_trailer(self, title, year=None):
        """Get the best trailer for a movie"""
        trailers = self.search_trailers(title, year, max_results=1)
        return trailers[0] if trailers else None
