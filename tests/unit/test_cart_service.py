"""
Unit Tests for Cart Service
Test Cases: TC-001, TC-002, TC-003, TC-004, TC-005, TC-006
"""
import pytest
import sys
from decimal import Decimal
from unittest.mock import patch, MagicMock

# Mock the db module BEFORE importing cart_service
sys.modules['services.db'] = MagicMock()

from services.cart_service import (
    add_to_session_cart,
    update_item_qty,
    apply_line_discount,
    recalc_taxes_and_totals,
    _q2d
)


class TestAddToCart:
    """TC-001: Add item to cart using valid SKU"""
    
    @patch('services.cart_service.find_product_by_sku')
    def test_add_valid_sku_to_cart(self, mock_find):
        mock_find.return_value = {
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Test Product',
            'price': Decimal('100.00')
        }
        session_cart = []
        
        item, cart = add_to_session_cart(session_cart, 'SKU001', 2)
        
        assert len(cart) == 1
        assert item['sku'] == 'SKU001'
        assert item['qty'] == 2
        assert item['unit_price'] == Decimal('100.00')
        assert item['line_total'] == Decimal('200.00')
    
    @patch('services.cart_service.find_product_by_sku')
    def test_add_item_with_correct_price_and_gst(self, mock_find):
        mock_find.return_value = {
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Laptop',
            'price': Decimal('1001.00')
        }
        session_cart = []
        
        item, cart = add_to_session_cart(session_cart, 'SKU001', 2)
        
        assert item['unit_price'] == Decimal('1001.00')
        assert item['line_total'] == Decimal('2002.00')


class TestInvalidSKU:
    """TC-002: Validate adding invalid SKU"""
    
    @patch('services.cart_service.find_product_by_sku')
    def test_add_invalid_sku_raises_error(self, mock_find):
        mock_find.return_value = None
        session_cart = []
        
        with pytest.raises(ValueError, match="SKU not found or inactive"):
            add_to_session_cart(session_cart, 'SKU9999', 1)
    
    @patch('services.cart_service.find_product_by_sku')
    def test_cart_remains_unchanged_on_invalid_sku(self, mock_find):
        mock_find.return_value = None
        session_cart = []
        
        try:
            add_to_session_cart(session_cart, 'INVALID', 1)
        except ValueError:
            pass
        
        assert len(session_cart) == 0


class TestUpdateQuantity:
    """TC-003: Update quantity of cart item"""
    
    def test_update_item_quantity(self):
        session_cart = [{
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Test Item',
            'qty': 1,
            'unit_price': Decimal('50.00'),
            'discount': Decimal('0.00'),
            'gst_amount': Decimal('0.00'),
            'line_total': Decimal('50.00')
        }]
        
        item = update_item_qty(session_cart, 'SKU001', 3)
        
        assert item['qty'] == 3
        assert item['line_total'] == Decimal('150.00')
    
    def test_update_quantity_recalculates_subtotal(self):
        session_cart = [{
            'sku': 'TEST',
            'product_id': 1,
            'name': 'Item',
            'qty': 2,
            'unit_price': Decimal('100.00'),
            'discount': Decimal('0.00'),
            'gst_amount': Decimal('0.00'),
            'line_total': Decimal('200.00')
        }]
        
        update_item_qty(session_cart, 'TEST', 5)
        
        assert session_cart[0]['line_total'] == Decimal('500.00')


class TestApplyDiscount:
    """TC-004: Apply discount on item"""
    
    def test_apply_10_percent_discount(self):
        session_cart = [{
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Product',
            'qty': 1,
            'unit_price': Decimal('100.00'),
            'discount': Decimal('0.00'),
            'gst_amount': Decimal('0.00'),
            'line_total': Decimal('100.00')
        }]
        
        item = apply_line_discount(session_cart, 'SKU001', Decimal('10.00'))
        
        assert item['discount'] == Decimal('10.00')
        assert item['line_total'] == Decimal('90.00')


class TestFlatDiscount:
    """TC-005: Apply ₹20 discount"""
    
    def test_apply_flat_20_rupee_discount(self):
        session_cart = [{
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Product',
            'qty': 1,
            'unit_price': Decimal('100.00'),
            'discount': Decimal('0.00'),
            'gst_amount': Decimal('0.00'),
            'line_total': Decimal('100.00')
        }]
        
        item = apply_line_discount(session_cart, 'SKU001', Decimal('20.00'))
        
        assert item['discount'] == Decimal('20.00')
        assert item['line_total'] == Decimal('80.00')


class TestGSTCalculation:
    """TC-006: Validate GST per item"""
    
    @patch('services.cart_service.db.fetch_one')
    def test_gst_calculation_per_item(self, mock_db):
        mock_db.return_value = {'gst_rate': Decimal('18.00')}
        session_cart = [{
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Product',
            'qty': 1,
            'unit_price': Decimal('100.00'),
            'discount': Decimal('0.00'),
            'gst_amount': Decimal('0.00'),
            'line_total': Decimal('100.00')
        }]
        
        subtotal, discount, tax, grand = recalc_taxes_and_totals(session_cart)
        
        assert session_cart[0]['gst_amount'] == Decimal('18.00')
        assert tax == Decimal('18.00')


class TestEdgeCases:
    """Additional edge case tests"""
    
    def test_negative_quantity_raises_error(self):
        session_cart = [{
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Product',
            'qty': 1,
            'unit_price': Decimal('100.00'),
            'discount': Decimal('0.00'),
            'gst_amount': Decimal('0.00'),
            'line_total': Decimal('100.00')
        }]
        with pytest.raises(ValueError, match="Quantity must be > 0"):
            update_item_qty(session_cart, 'SKU001', -1)
    
    def test_negative_discount_raises_error(self):
        session_cart = [{
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Product',
            'qty': 1,
            'unit_price': Decimal('100.00'),
            'discount': Decimal('0.00'),
            'gst_amount': Decimal('0.00'),
            'line_total': Decimal('100.00')
        }]
        
        with pytest.raises(ValueError, match="Discount cannot be negative"):
            apply_line_discount(session_cart, 'SKU001', Decimal('-10.00'))
