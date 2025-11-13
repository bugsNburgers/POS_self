# Unit Tests for import_service.py
# TC-019: Import .csv item list
# TC-020: Upload invalid file

import pytest
from unittest.mock import patch, MagicMock
from services import import_service

class TestImportService:
    """Unit tests for import service"""
    
    def test_validate_product_row_valid(self):
        """TC-019: Test valid product row validation"""
        row = {
            'sku': 'SKU001',
            'name': 'Test Product',
            'price': '99.99',
            'gst_rate': '18.0',
            'stock': '100'
        }
        errors = import_service.validate_product_row(row)
        assert errors == []
    
    def test_validate_product_row_missing_sku(self):
        """TC-020: Test missing required field (SKU)"""
        row = {
            'name': 'Test Product',
            'price': '99.99'
        }
        errors = import_service.validate_product_row(row)
        assert len(errors) > 0
        assert any('sku' in err.lower() for err in errors)
    
    def test_validate_product_row_missing_name(self):
        """TC-020: Test missing required field (name)"""
        row = {
            'sku': 'SKU001',
            'price': '99.99'
        }
        errors = import_service.validate_product_row(row)
        assert len(errors) > 0
        assert any('name' in err.lower() for err in errors)
    
    def test_validate_product_row_missing_price(self):
        """TC-020: Test missing required field (price)"""
        row = {
            'sku': 'SKU001',
            'name': 'Test Product'
        }
        errors = import_service.validate_product_row(row)
        assert len(errors) > 0
        assert any('price' in err.lower() for err in errors)
    
    def test_validate_product_row_negative_price(self):
        """TC-020: Test invalid negative price"""
        row = {
            'sku': 'SKU001',
            'name': 'Test Product',
            'price': '-10.00'
        }
        errors = import_service.validate_product_row(row)
        assert len(errors) > 0
        assert any('negative' in err.lower() for err in errors)
    
    def test_validate_product_row_invalid_price_format(self):
        """TC-020: Test invalid price format"""
        row = {
            'sku': 'SKU001',
            'name': 'Test Product',
            'price': 'abc'
        }
        errors = import_service.validate_product_row(row)
        assert len(errors) > 0
        assert any('price' in err.lower() for err in errors)
    
    def test_validate_product_row_invalid_gst_rate(self):
        """TC-020: Test invalid GST rate (>100)"""
        row = {
            'sku': 'SKU001',
            'name': 'Test Product',
            'price': '99.99',
            'gst_rate': '150'
        }
        errors = import_service.validate_product_row(row)
        assert len(errors) > 0
        assert any('gst' in err.lower() for err in errors)
    
    def test_validate_product_row_negative_stock(self):
        """TC-020: Test invalid negative stock"""
        row = {
            'sku': 'SKU001',
            'name': 'Test Product',
            'price': '99.99',
            'stock': '-5'
        }
        errors = import_service.validate_product_row(row)
        assert len(errors) > 0
        assert any('stock' in err.lower() for err in errors)
    
    @patch('services.import_service.db')
    def test_import_from_csv_success(self, mock_db):
        """TC-019: Test successful CSV import"""
        csv_content = b"sku,name,price,gst_rate,stock,low_stock_threshold\nSKU001,Product1,99.99,18.0,100,10"
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_csv(csv_content)
        
        assert result['total'] == 1
        assert len(result['success']) == 1
        assert len(result['errors']) == 0
        assert result['success'][0]['sku'] == 'SKU001'
    
    @patch('services.import_service.db')
    def test_import_from_csv_with_errors(self, mock_db):
        """TC-020: Test CSV import with validation errors"""
        # Missing required fields
        csv_content = b"sku,name,price\nSKU001,,99.99"
        
        result = import_service.import_from_csv(csv_content)
        
        assert result['total'] == 1
        assert len(result['success']) == 0
        assert len(result['errors']) == 1
        assert result['errors'][0]['row'] == 1
    
    @patch('services.import_service.db')
    def test_import_from_json_success(self, mock_db):
        """TC-019: Test successful JSON import"""
        json_content = b'{"products": [{"sku": "SKU001", "name": "Product1", "price": 99.99}]}'
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_json(json_content)
        
        assert result['total'] == 1
        assert len(result['success']) == 1
        assert len(result['errors']) == 0
    
    @patch('services.import_service.db')
    def test_import_from_json_invalid_format(self, mock_db):
        """TC-020: Test JSON import with invalid format"""
        json_content = b'{invalid json}'
        
        result = import_service.import_from_json(json_content)
        
        assert len(result['errors']) > 0
        assert any('json' in err['errors'][0].lower() for err in result['errors'])
    
    def test_get_import_template_csv(self):
        """Test CSV template generation"""
        template = import_service.get_import_template_csv()
        assert 'sku,name,price' in template
        assert 'SKU001' in template
    
    def test_get_import_template_json(self):
        """Test JSON template generation"""
        template = import_service.get_import_template_json()
        assert '"sku"' in template
        assert '"SKU001"' in template
        assert '"products"' in template
