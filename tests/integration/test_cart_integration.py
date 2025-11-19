"""
Integration Tests for Cart Module  
Test Cases: TC-003 (Integration), TC-006 (Integration)
"""
import pytest
import sys
from decimal import Decimal
from unittest.mock import patch, MagicMock

# Mock the db module
sys.modules['services.db'] = MagicMock()

from services.cart_service import (
    add_to_session_cart,
    update_item_qty,
    apply_line_discount,
    recalc_taxes_and_totals
)


class TestCartIntegration:
    """Integration tests for cart operations"""
    
    @patch('services.cart_service.find_product_by_sku')
    @patch('services.cart_service.db.fetch_one')
    def test_add_item_and_calculate_gst_integration(self, mock_db, mock_find):
        """TC-006: Add item and verify GST calculation (Integration)"""
        mock_find.return_value = {
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Laptop',
            'price': Decimal('1000.00')
        }
        mock_db.return_value = {'gst_rate': Decimal('18.00')}
        
        session_cart = []
        item, cart = add_to_session_cart(session_cart, 'SKU001', 1)
        subtotal, discount, tax, grand = recalc_taxes_and_totals(cart)
        
        assert len(cart) == 1
        assert cart[0]['gst_amount'] == Decimal('180.00')
        assert tax == Decimal('180.00')
        assert grand == Decimal('1180.00')
    
    @patch('services.cart_service.find_product_by_sku')
    def test_add_update_quantity_flow(self, mock_find):
        """TC-003: Integration test for add then update quantity"""
        mock_find.return_value = {
            'sku': 'ITEM1',
            'product_id': 1,
            'name': 'Product',
            'price': Decimal('50.00')
        }
        
        session_cart = []
        add_to_session_cart(session_cart, 'ITEM1', 2)
        assert session_cart[0]['qty'] == 2
        assert session_cart[0]['line_total'] == Decimal('100.00')
        
        update_item_qty(session_cart, 'ITEM1', 5)
        assert session_cart[0]['qty'] == 5
        assert session_cart[0]['line_total'] == Decimal('250.00')
    
    @patch('services.cart_service.find_product_by_sku')
    @patch('services.cart_service.db.fetch_one')
    def test_full_cart_workflow_with_discount_and_gst(self, mock_db, mock_find):
        """Complete workflow: Add → Discount → GST calculation"""
        mock_find.return_value = {
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Product',
            'price': Decimal('100.00')
        }
        mock_db.return_value = {'gst_rate': Decimal('18.00')}
        
        session_cart = []
        add_to_session_cart(session_cart, 'SKU001', 1)
        apply_line_discount(session_cart, 'SKU001', Decimal('10.00'))
        subtotal, discount_total, tax, grand = recalc_taxes_and_totals(session_cart)
        
        assert session_cart[0]['discount'] == Decimal('10.00')
        assert session_cart[0]['gst_amount'] == Decimal('16.20')
        assert grand == Decimal('106.20')
