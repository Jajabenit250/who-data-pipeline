import unittest
from src.transformer import DataTransformer
from src.models import GhoDataRecord

class TestTransformer(unittest.TestCase):
    def setUp(self):
        self.transformer = DataTransformer()
        # Inject valid metadata for testing strict validation
        self.transformer.set_metadata(['KEN'], ['AFR'])

    def test_sex_mapping(self):
        # Test SEX mapping logic
        self.assertEqual(self.transformer._map_sex("MLE"), "MLE")
        self.assertEqual(self.transformer._map_sex("SEX_FMLE"), "FMLE")
        self.assertEqual(self.transformer._map_sex("INVALID"), "UNK")
        self.assertEqual(self.transformer._map_sex(None), "UNK")

    def test_transform_batch(self):
        # Create a mock record
        record = GhoDataRecord(
            Id=1,
            IndicatorCode="TEST_IND",
            SpatialDimType="COUNTRY",
            SpatialDim="KEN",
            ParentLocationCode="AFR",
            TimeDim=2021,
            Dim1Type="SEX",
            Dim1="MLE",
            Value="10.5",
            NumericValue=10.5
        )
        
        result = self.transformer.transform([record])
        
        # Verify structure
        self.assertIn('locations', result)
        self.assertIn('observations', result)
        
        # Verify content
        obs = result['observations'][0]
        self.assertEqual(obs['indicator_code'], "TEST_IND")
        self.assertEqual(obs['location_code'], "KEN")
        self.assertEqual(obs['sex'], "MLE")
        self.assertEqual(obs['numeric_value'], 10.5)

if __name__ == '__main__':
    unittest.main()
