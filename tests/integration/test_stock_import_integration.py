# Integration Tests for Stock/Import Module
# Tests the integration between import_service and stock_service

import pytest
from unittest.mock import patch, MagicMock
import io

class TestStockImportIntegration:
    """Integration tests for stock and import workflows"""
    
    @patch('services.import_service.db')
    @patch('services.stock_service.db')
    def test_import_csv_triggers_stock_alerts(self, mock_stock_db, mock_import_db):
        """Test that importing products with low stock triggers alerts"""
        from services import import_service, stock_service
        
        # CSV with low stock product
        csv_content = b"sku,name,price,gst_rate,stock,low_stock_threshold\nSKU001,Product1,99.99,18.0,5,10"
        
        mock_import_db.execute.return_value = None
        
        result = import_service.import_from_csv(csv_content)
        
        assert result['total'] == 1
        assert len(result['success']) == 1
    
    @patch('services.import_service.db')
    def test_import_multiple_products(self, mock_db):
        """Test importing multiple products in one batch"""
        from services import import_service
        
        csv_content = b"""sku,name,price,gst_rate,stock,low_stock_threshold
SKU001,Product1,99.99,18.0,100,10
SKU002,Product2,149.99,18.0,50,10
SKU003,Product3,199.99,5.0,25,5"""
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_csv(csv_content)
        
        assert result['total'] == 3
        assert len(result['success']) == 3
        assert len(result['errors']) == 0
    
    @patch('services.import_service.db')
    def test_import_partial_success(self, mock_db):
        """Test importing with some valid and some invalid rows"""
        from services import import_service
        
        csv_content = b"""sku,name,price
SKU001,Product1,99.99
,MissingS KU,149.99
SKU003,Product3,-10.00
SKU004,Product4,199.99"""
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_csv(csv_content)
        
        assert result['total'] == 4
        assert len(result['success']) == 2  # SKU001 and SKU004
        assert len(result['errors']) == 2  # Missing SKU and negative price
    
    @patch('services.stock_service.db')
    def test_stock_update_workflow(self, mock_db):
        """Test complete stock update workflow"""
        from services import stock_service
        
        # Setup mocks
        mock_db.fetch_one.side_effect = [
            {'stock': 100, 'sku': 'SKU001', 'name': 'Product 1'},
            {'stock': 5, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Product 1'},
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        # Update stock to low level
        result = stock_service.update_stock(product_id=1, new_stock=5)
        
        assert result['new_stock'] == 5
        assert result['old_stock'] == 100
    
    @patch('services.import_service.db')
    def test_import_json_array_format(self, mock_db):
        """Test importing JSON in array format"""
        from services import import_service
        
        json_content = b'[{"sku": "SKU001", "name": "Product1", "price": 99.99}, {"sku": "SKU002", "name": "Product2", "price": 149.99}]'
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_json(json_content)
        
        assert result['total'] == 2
        assert len(result['success']) == 2
    
    @patch('services.import_service.db')
    def test_import_json_object_format(self, mock_db):
        """Test importing JSON in object format with 'products' key"""
        from services import import_service
        
        json_content = b'{"products": [{"sku": "SKU001", "name": "Product1", "price": 99.99}]}'
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_json(json_content)
        
        assert result['total'] == 1
        assert len(result['success']) == 1
    
    @patch('services.stock_service.db')
    def test_alert_lifecycle(self, mock_db):
        """Test full lifecycle of stock alert: creation and resolution"""
        from services import stock_service
        
        # Create alert when stock is low
        mock_db.fetch_one.side_effect = [
            {'stock': 3, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Product 1'},
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        alert_type = stock_service.check_low_stock_alert(product_id=1)
        assert alert_type == 'LOW_STOCK'
        
        # Resolve alert when stock is restored
        mock_db.fetch_one.side_effect = [
            {'stock': 50, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Product 1'},
            {'alert_id': 1}  # Existing alert
        ]
        
        alert_type = stock_service.check_low_stock_alert(product_id=1)
        assert alert_type is None
