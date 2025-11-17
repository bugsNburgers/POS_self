# Unit Tests for stock_service.py
# TC-021: Manual stock update
# TC-022: Low stock warning

import pytest
from unittest.mock import patch, MagicMock
from services import stock_service

class TestStockService:
    """Unit tests for stock management service"""
    
    @patch('services.stock_service.db')
    def test_update_stock_success(self, mock_db):
        """TC-021: Test successful manual stock update"""
        # Mock database responses
        mock_db.fetch_one.side_effect = [
            {'stock': 50, 'sku': 'SKU001', 'name': 'Test Product'},  # For update_stock
            {'stock': 100, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Test Product'},  # For check_low_stock_alert
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        result = stock_service.update_stock(
            product_id=1,
            new_stock=100,
            notes="Restock"
        )
        
        assert result['product_id'] == 1
        assert result['sku'] == 'SKU001'
        assert result['old_stock'] == 50
        assert result['new_stock'] == 100
        assert result['change'] == 50
    
    @patch('services.stock_service.db')
    def test_update_stock_product_not_found(self, mock_db):
        """TC-021: Test stock update with invalid product ID"""
        mock_db.fetch_one.return_value = None
        
        with pytest.raises(ValueError) as exc_info:
            stock_service.update_stock(product_id=999, new_stock=100)
        
        assert "not found" in str(exc_info.value).lower()
    
    @patch('services.stock_service.db')
    def test_update_stock_by_sku(self, mock_db):
        """TC-021: Test stock update by SKU"""
        mock_db.fetch_one.side_effect = [
            {'product_id': 1},  # First call to get product_id
            {'stock': 50, 'sku': 'SKU001', 'name': 'Test Product'},  # Second call in update_stock
            {'stock': 100, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Test Product'},  # For check_low_stock_alert
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        result = stock_service.update_stock_by_sku('SKU001', 100)
        
        assert result['sku'] == 'SKU001'
        assert result['new_stock'] == 100
    
    @patch('services.stock_service.db')
    def test_adjust_stock_positive(self, mock_db):
        """TC-021: Test positive stock adjustment"""
        mock_db.fetch_one.side_effect = [
            {'stock': 50},  # For adjust_stock
            {'stock': 50, 'sku': 'SKU001', 'name': 'Test Product'},  # For update_stock
            {'stock': 75, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Test Product'},  # For check_low_stock_alert
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        result = stock_service.adjust_stock(product_id=1, adjustment=25)
        
        assert result['new_stock'] == 75
        assert result['change'] == 25
    
    @patch('services.stock_service.db')
    def test_adjust_stock_negative(self, mock_db):
        """TC-021: Test negative stock adjustment"""
        mock_db.fetch_one.side_effect = [
            {'stock': 50},
            {'stock': 50, 'sku': 'SKU001', 'name': 'Test Product'},
            {'stock': 30, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Test Product'},  # For check_low_stock_alert
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        result = stock_service.adjust_stock(product_id=1, adjustment=-20)
        
        assert result['new_stock'] == 30
        assert result['change'] == -20
    
    @patch('services.stock_service.db')
    def test_adjust_stock_prevents_negative(self, mock_db):
        """TC-021: Test that adjustment prevents negative stock"""
        mock_db.fetch_one.side_effect = [
            {'stock': 10},
            {'stock': 10, 'sku': 'SKU001', 'name': 'Test Product'},
            {'stock': 0, 'low_stock_threshold': 10, 'sku': 'SKU001', 'name': 'Test Product'},  # For check_low_stock_alert
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        result = stock_service.adjust_stock(product_id=1, adjustment=-20)
        
        assert result['new_stock'] == 0  # Should not go negative
    
    @patch('services.stock_service.db')
    def test_check_low_stock_alert_creates_alert(self, mock_db):
        """TC-022: Test low stock alert creation"""
        mock_db.fetch_one.side_effect = [
            {
                'stock': 5,
                'low_stock_threshold': 10,
                'sku': 'SKU001',
                'name': 'Test Product'
            },
            None  # No existing alert
        ]
        mock_db.execute.return_value = None
        
        result = stock_service.check_low_stock_alert(product_id=1)
        
        assert result == 'LOW_STOCK'
        assert mock_db.execute.called
    
    @patch('services.stock_service.db')
    def test_check_low_stock_alert_out_of_stock(self, mock_db):
        """TC-022: Test out of stock alert"""
        mock_db.fetch_one.side_effect = [
            {
                'stock': 0,
                'low_stock_threshold': 10,
                'sku': 'SKU001',
                'name': 'Test Product'
            },
            None
        ]
        mock_db.execute.return_value = None
        
        result = stock_service.check_low_stock_alert(product_id=1)
        
        assert result == 'OUT_OF_STOCK'
    
    @patch('services.stock_service.db')
    def test_check_low_stock_alert_resolves(self, mock_db):
        """TC-022: Test alert resolution when stock is restored"""
        mock_db.fetch_one.side_effect = [
            {
                'stock': 50,
                'low_stock_threshold': 10,
                'sku': 'SKU001',
                'name': 'Test Product'
            },
            {'alert_id': 1}  # Existing alert
        ]
        mock_db.execute.return_value = None
        
        result = stock_service.check_low_stock_alert(product_id=1)
        
        assert result is None
        # Should have resolved the alert
        assert mock_db.execute.called
    
    @patch('services.stock_service.db')
    def test_get_low_stock_products(self, mock_db):
        """TC-022: Test getting list of low stock products"""
        mock_db.fetch_all.return_value = [
            {'product_id': 1, 'sku': 'SKU001', 'name': 'Product 1', 'stock': 5, 'low_stock_threshold': 10, 'status': 'LOW_STOCK'},
            {'product_id': 2, 'sku': 'SKU002', 'name': 'Product 2', 'stock': 0, 'low_stock_threshold': 10, 'status': 'OUT_OF_STOCK'}
        ]
        
        result = stock_service.get_low_stock_products()
        
        assert len(result) == 2
        assert result[0]['status'] == 'LOW_STOCK'
        assert result[1]['status'] == 'OUT_OF_STOCK'
    
    @patch('services.stock_service.db')
    def test_get_active_alerts(self, mock_db):
        """TC-022: Test getting active stock alerts"""
        mock_db.fetch_all.return_value = [
            {
                'alert_id': 1,
                'alert_type': 'LOW_STOCK',
                'product_id': 1,
                'sku': 'SKU001',
                'name': 'Product 1'
            }
        ]
        
        result = stock_service.get_active_alerts()
        
        assert len(result) == 1
        assert result[0]['alert_type'] == 'LOW_STOCK'
    
    @patch('services.stock_service.db')
    def test_get_stock_update_history(self, mock_db):
        """TC-021: Test getting stock update history"""
        mock_db.fetch_all.return_value = [
            {
                'update_id': 1,
                'old_stock': 50,
                'new_stock': 100,
                'sku': 'SKU001',
                'update_type': 'MANUAL'
            }
        ]
        
        result = stock_service.get_stock_update_history(limit=10)
        
        assert len(result) == 1
        assert result[0]['new_stock'] == 100
    
    @patch('services.stock_service.db')
    def test_update_low_stock_threshold(self, mock_db):
        """TC-022: Test updating low stock threshold"""
        mock_db.execute.return_value = None
        mock_db.fetch_one.side_effect = [
            {'stock': 50, 'low_stock_threshold': 20, 'sku': 'SKU001', 'name': 'Test'},
            None
        ]
        
        result = stock_service.update_low_stock_threshold(product_id=1, new_threshold=5)
        
        assert result is True
        assert mock_db.execute.called
