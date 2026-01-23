"""
WHO GHO OData API Extractor
"""

import json
import logging
import time
from typing import List, Dict, Optional, Any, Generator
from datetime import datetime
import urllib.parse

import requests

# Configure logging
logger = logging.getLogger(__name__)

class WhoGhoExtractor:
    """
    Extractor for WHO Global Health Observatory (GHO) OData API.
    
    Documentation: https://ghoapi.azureedge.net/
    """
    
    BASE_URL = "https://ghoapi.azureedge.net/api"
    MAX_RETRIES = 3
    RETRY_DELAY = 1  # seconds
    PAGE_SIZE = 1000

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'WhoGhoExtractor/1.0',
            'Accept': 'application/json'
        })

    def _make_request(self, url: str) -> Dict[str, Any]:
        """
        Make a request to the API with retry logic.
        """
        for attempt in range(self.MAX_RETRIES):
            try:
                response = self.session.get(url, timeout=30)
                response.raise_for_status()
                return response.json()
            except requests.exceptions.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}/{self.MAX_RETRIES}): {e}")
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(self.RETRY_DELAY * (2 ** attempt))
                else:
                    logger.error(f"Max retries exceeded for URL: {url}")
                    raise

    def fetch_odata_pages(self, endpoint: str, query_params: Optional[Dict[str, Any]] = None) -> Generator[List[Dict[str, Any]], None, None]:
        """
        Yield records from an OData endpoint page by page.
        This allows processing large datasets without loading everything into memory.
        """
        if query_params is None:
            query_params = {}
        
        url = f"{self.BASE_URL}/{endpoint}"
        
        # Initial parameters
        params = query_params.copy()
        if '$top' not in params:
            params['$top'] = self.PAGE_SIZE
        
        total_fetched = 0
        
        while True:
            # Construct URL with params for the first request
            # For subsequent requests, use @odata.nextLink which is a full URL
            if url.startswith("http"):
                 request_url = url
                 request_params = params if url == f"{self.BASE_URL}/{endpoint}" else {}
            else:
                 request_url = f"{self.BASE_URL}/{endpoint}"
                 request_params = params

            logger.info(f"Fetching: {request_url} with params {request_params}")
            
            try:
                response = self.session.get(request_url, params=request_params, timeout=30)
                response.raise_for_status()
                data = response.json()
            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch data: {e}")
                raise
            
            values = data.get('value', [])
            if values:
                yield values
                
            total_fetched += len(values)
            logger.info(f"Yielded batch of {len(values)} records. Total processed so far: {total_fetched}")

            # Check for next link
            next_link = data.get('@odata.nextLink')
            if next_link:
                url = next_link
                # Clear params as next_link usually contains them
                params = {} 
            else:
                break
                
    def _fetch_all_compatible(self, endpoint: str, query_params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Helper to fetch all pages into a list (for metadata).
        """
        all_data = []
        for page in self.fetch_odata_pages(endpoint, query_params):
            all_data.extend(page)
        return all_data

    def get_dimensions(self) -> List[Dict[str, Any]]:
        """
        Retrieving the list of available dimensions
        GET /api/Dimension
        """
        logger.info("Fetching Dimensions...")
        return self._fetch_all_compatible("Dimension")

    def get_dimension_values(self, dimension_code: str) -> List[Dict[str, Any]]:
        """
        Retrieving a list of available values for a specific dimension
        GET /api/DIMENSION/{code}/DimensionValues
        """
        logger.info(f"Fetching values for dimension: {dimension_code}")
        return self._fetch_all_compatible(f"DIMENSION/{dimension_code}/DimensionValues")

    def get_indicators(self, filter_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Retrieving the indicators list
        GET /api/Indicator
        """
        logger.info("Fetching Indicators...")
        params = {}
        if filter_name:
            safe_name = filter_name.replace("'", "''")
            params['$filter'] = f"contains(IndicatorName,'{safe_name}')"
        
        return self._fetch_all_compatible("Indicator", query_params=params)

    def get_indicator_by_code(self, indicator_code: str) -> List[Dict[str, Any]]:
        """
        Retrieve a specific indicator details by code.
        """
        params = {'$filter': f"IndicatorCode eq '{indicator_code}'"}
        return self._fetch_all_compatible("Indicator", query_params=params)

    def _build_filter_params(self, 
                             filter_str: Optional[str] = None,
                             start_year: Optional[int] = None, 
                             end_year: Optional[int] = None,
                             min_updated_at: Optional[datetime] = None) -> Dict[str, Any]:
        """Helper to construct OData filter parameters."""
        params = {}
        filters = []
        
        if filter_str:
            filters.append(filter_str)
            
        if start_year:
            filters.append(f"date(TimeDimensionBegin) ge {start_year}-01-01")
            
        if end_year:
            filters.append(f"date(TimeDimensionBegin) lt {end_year + 1}-01-01")
            
        if min_updated_at:
            iso_date = min_updated_at.strftime('%Y-%m-%dT%H:%M:%SZ')
            filters.append(f"Date ge {iso_date}")
            
        if filters:
            params['$filter'] = " and ".join(filters)
            
        return params

    def get_data(self, 
                 indicator_code: str, 
                 filter_str: Optional[str] = None,
                 start_year: Optional[int] = None, 
                 end_year: Optional[int] = None,
                 min_updated_at: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """
        Retrieving indicator data (List version).
        Wrapper around the streaming implementation for backward compatibility.
        """
        # Use simple list collection from the typed generator would mean strict typing, 
        # but this method returns Dicts. 
        # So we use fetch_odata_pages directly.
        
        params = self._build_filter_params(filter_str, start_year, end_year, min_updated_at)
        logger.info(f"Fetching data for indicator: {indicator_code}")
        
        try:
            return self._fetch_all_compatible(indicator_code, query_params=params)
        except (requests.exceptions.JSONDecodeError, requests.exceptions.HTTPError, ValueError) as e:
            if min_updated_at:
                logger.warning(f"Incremental fetch failed for {indicator_code} with error: {e}. Falling back to full load.")
                # Fallback: Rebuild params without Date (assuming min_updated_at contributed to it)
                fallback_params = self._build_filter_params(filter_str, start_year, end_year, None)
                return self._fetch_all_compatible(indicator_code, query_params=fallback_params)
            raise e

    # Typed Methods returning Pydantic Models

    def get_dimensions_typed(self) -> List['GhoDimension']: # type: ignore
        from .models import GhoDimension
        data = self.get_dimensions()
        return [GhoDimension(**d) for d in data]

    def get_dimension_values_typed(self, dimension_code: str) -> List['GhoDimensionValue']: # type: ignore
        from .models import GhoDimensionValue
        data = self.get_dimension_values(dimension_code)
        return [GhoDimensionValue(**d) for d in data]

    def get_indicators_typed(self, filter_name: Optional[str] = None) -> List['GhoIndicator']: # type: ignore
        from .models import GhoIndicator
        data = self.get_indicators(filter_name)
        return [GhoIndicator(**d) for d in data]
        
    def get_data_typed_pages(self, 
                 indicator_code: str, 
                 filter_str: Optional[str] = None,
                 start_year: Optional[int] = None, 
                 end_year: Optional[int] = None,
                 min_updated_at: Optional[datetime] = None) -> Generator[List['GhoDataRecord'], None, None]: # type: ignore
        """
        Yields pages of typed GhoDataRecord objects.
        """
        from .models import GhoDataRecord
        
        params = self._build_filter_params(filter_str, start_year, end_year, min_updated_at)
        
        try:
            for page in self.fetch_odata_pages(indicator_code, query_params=params):
                yield [GhoDataRecord(**d) for d in page]
                
        except (requests.exceptions.JSONDecodeError, requests.exceptions.HTTPError, ValueError) as e:
             if min_updated_at:
                logger.warning(f"Incremental stream failed for {indicator_code} with error: {e}. Falling back to full load stream.")
                # Fallback: Rebuild params without Date
                fallback_params = self._build_filter_params(filter_str, start_year, end_year, None)
                
                for page in self.fetch_odata_pages(indicator_code, query_params=fallback_params):
                    yield [GhoDataRecord(**d) for d in page]
             else:
                raise


