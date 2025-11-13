# System Tests for Stock/Import Module
# End-to-end system tests

import pytest
from unittest.mock import patch, MagicMock

class TestStockImportSystem:
    """System-level tests for stock and import functionality"""
    
    @patch('services.import_service.db')
    @patch('services.stock_service.db')
    def test_complete_import_and_stock_management_workflow(self, mock_stock_db, mock_import_db):
        """
        End-to-end test: Import products -> Update stock -> Check alerts
        Tests TC-019, TC-021, TC-022 together
        """
        from services import import_service, stock_service
        
        # Step 1: Import products from CSV
        csv_content = b"""sku,name,price,gst_rate,stock,low_stock_threshold
SKU001,Laptop,999.99,18.0,50,10
SKU002,Mouse,29.99,18.0,5,10
SKU003,Keyboard,79.99,18.0,0,10"""
        
        mock_import_db.execute.return_value = None
        
        import_result = import_service.import_from_csv(csv_content)
        
        # Verify import
        assert import_result['total'] == 3
        assert len(import_result['success']) == 3
        assert len(import_result['errors']) == 0
        
        # Step 2: Update stock for one product
        mock_stock_db.fetch_one.side_effect = [
            {'stock': 50, 'sku': 'SKU001', 'name': 'Laptop'},
            {'stock': 30, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Laptop'},
            None  # No existing alert
        ]
        mock_stock_db.execute.return_value = None
        
        update_result = stock_service.update_stock(
            product_id=1,
            new_stock=30,
            notes="Sold 20 units"
        )
        
        assert update_result['new_stock'] == 30
        assert update_result['change'] == -20
        
        # Step 3: Check low stock alerts
        mock_stock_db.fetch_all.return_value = [
            {'product_id': 2, 'sku': 'SKU002', 'stock': 5, 'status': 'LOW_STOCK'},
            {'product_id': 3, 'sku': 'SKU003', 'stock': 0, 'status': 'OUT_OF_STOCK'}
        ]
        
        low_stock = stock_service.get_low_stock_products()
        
        assert len(low_stock) == 2
        assert any(p['sku'] == 'SKU002' for p in low_stock)
        assert any(p['sku'] == 'SKU003' for p in low_stock)
    
    @patch('services.import_service.db')
    def test_import_error_handling(self, mock_db):
        """
        TC-020: Test system handles various import errors gracefully
        """
        from services import import_service
        
        # Invalid CSV with multiple error types
        csv_content = b"""sku,name,price
,NoSKU,99.99
SKU002,,149.99
SKU003,NegativePrice,-50.00
SKU004,InvalidPrice,abc
SKU005,ValidProduct,199.99"""
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_csv(csv_content)
        
        # Should have exactly 1 success and 4 errors
        assert result['total'] == 5
        assert len(result['success']) == 1
        assert len(result['errors']) == 4
        
        # Verify error details are captured
        assert all('row' in err for err in result['errors'])
        assert all('errors' in err for err in result['errors'])
    
    @patch('services.stock_service.db')
    def test_stock_alert_management_workflow(self, mock_db):
        """
        TC-022: Test complete alert lifecycle
        Low stock -> Alert created -> Restock -> Alert resolved
        """
        from services import stock_service
        
        # Scenario: Product goes low, alert created
        mock_db.fetch_one.side_effect = [
            {'stock': 3, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Product'},
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        alert1 = stock_service.check_low_stock_alert(product_id=1)
        assert alert1 == 'LOW_STOCK'
        
        # Scenario: Product restocked, alert resolved
        mock_db.fetch_one.side_effect = [
            {'stock': 100, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Product'},
            {'alert_id': 1}  # Existing alert
        ]
        
        alert2 = stock_service.check_low_stock_alert(product_id=1)
        assert alert2 is None
    
    @patch('services.import_service.db')
    def test_large_batch_import(self, mock_db):
        """
        Test importing a large batch of products
        """
        from services import import_service
        
        # Generate CSV with 50 products
        csv_lines = ["sku,name,price,gst_rate,stock"]
        for i in range(1, 51):
            csv_lines.append(f"SKU{i:03d},Product{i},99.99,18.0,100")
        
        csv_content = "\n".join(csv_lines).encode('utf-8')
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_csv(csv_content)
        
        assert result['total'] == 50
        assert len(result['success']) == 50
        assert len(result['errors']) == 0
    
    @patch('services.stock_service.db')
    def test_threshold_update_triggers_recheck(self, mock_db):
        """
        TC-022: Test that updating threshold triggers alert recheck
        """
        from services import stock_service
        
        # Update threshold
        mock_db.execute.return_value = None
        mock_db.fetch_one.side_effect = [
            {'stock': 15, 'low_stock_threshold': 20, 'sku': 'SKU001', 'name': 'Product'},
            None  # No existing alert
        ]
        
        result = stock_service.update_low_stock_threshold(product_id=1, new_threshold=20)
        
        assert result is True
        # Should have checked for alerts
        assert mock_db.fetch_one.called
    
    @patch('services.import_service.db')
    def test_json_import_comprehensive(self, mock_db):
        """
        TC-019: Comprehensive JSON import test
        """
        from services import import_service
        
        json_content = b'''{
            "products": [
                {"sku": "SKU001", "name": "Product1", "price": 99.99, "gst_rate": 18.0, "stock": 100},
                {"sku": "SKU002", "name": "Product2", "price": 149.99, "gst_rate": 5.0, "stock": 50},
                {"sku": "SKU003", "name": "Product3", "price": 199.99}
            ]
        }'''
        
        mock_db.execute.return_value = None
        
        result = import_service.import_from_json(json_content)
        
        assert result['total'] == 3
        assert len(result['success']) == 3
        assert len(result['errors']) == 0
