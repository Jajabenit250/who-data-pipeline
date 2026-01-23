"""
Test script for ETL Pipeline with UUIDs, Incremental Logic (DB-based), and Locations
"""
import unittest
import sys
import os
import json
from unittest.mock import MagicMock

# 1. Setup Mocks BEFORE importing pipeline/loader
mock_psycopg2 = MagicMock()
mock_extras = MagicMock()

sys.modules["psycopg2"] = mock_psycopg2
sys.modules["psycopg2.extras"] = mock_extras

from src.pipeline import ETLPipeline

class TestUUIDPipeline(unittest.TestCase):

    def setUp(self):
        mock_psycopg2.reset_mock()
        mock_extras.reset_mock()

    def test_pipeline_incremental_db(self):
        # Setup Mock DB Connection
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        # 1. First Run (Full / No DB state)
        print("\n--- Running Run 1 (Initial) ---")
        pipeline = ETLPipeline()
        
        # Mock loader methods
        pipeline.loader.get_last_scraped = MagicMock(return_value=None)
        pipeline.loader.update_last_scraped = MagicMock()
        pipeline.loader.load_metadata = MagicMock() # Mock metadata load
        
        # Mock Extractor to return some data
        from src.models import GhoDataRecord
        pipeline.extractor.get_dimensions_typed = MagicMock(return_value=[])
        pipeline.extractor.get_dimension_values = MagicMock(return_value=[])
        
        sample_record = GhoDataRecord(
             Id=12345,
             IndicatorCode="WHOSIS_000001",
             SpatialDim="KEN",
             SpatialDimType="COUNTRY",
             TimeDim=2021,
             Dim1Type="SEX",
             Dim1="MLE",
             ParentLocationCode="AFR",
             Value="10.5",
             NumericValue=10.5
        )
        pipeline.extractor.get_data_typed = MagicMock(return_value=[sample_record])
        
        pipeline.run("WHOSIS_000001", start_year=2021, end_year=2021)
        
        # Verify DB interactions
        # We expect loader.load() to call _upsert_locations, _upsert_indicators, _upsert_observations
        # Since we spy on the real methods usually, unless we mocked loader.load itself?
        # In setup, we mocked psycopg2, so real loader methods run but execute against mock cursor.
        
        mock_conn.commit.assert_called() 
        
        # Verify State Update Call
        pipeline.loader.update_last_scraped.assert_called()
        print("SUCCESS: update_last_scraped was called.")

        # 2. Second Run (Incremental)
        print("\n--- Running Run 2 (Incremental) ---")
        pipeline2 = ETLPipeline()
        
        # Mock loader.get_last_scraped to return a date (Simulate existing state)
        from datetime import datetime
        last_date = datetime(2025, 1, 1)
        pipeline2.loader.get_last_scraped = MagicMock(return_value=last_date)
        pipeline2.loader.update_last_scraped = MagicMock()
        pipeline2.loader.load_metadata = MagicMock()
        
        # Spy on extractor
        pipeline2.extractor.get_data_typed_pages = MagicMock(return_value=[])
        
        pipeline2.run("WHOSIS_000001")
        
        # Verify min_updated_at was passed to extractor
        args, kwargs = pipeline2.extractor.get_data_typed_pages.call_args
        self.assertEqual(kwargs.get('min_updated_at'), last_date)
        print("SUCCESS: Incremental filter (from DB) used.")

if __name__ == '__main__':
    unittest.main()
