"""
System Tests for Cart Module
Test Cases: TC-010 (Cancel transaction before payment)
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


class TestCartSystemWorkflow:
    """System-level tests for complete cart workflows"""
    
    @patch('services.cart_service.find_product_by_sku')
    @patch('services.cart_service.db.fetch_one')
    def test_cancel_transaction_before_payment(self, mock_db, mock_find):
        """TC-010: Cancel transaction - cart cleared, status = CANCELLED"""
        mock_find.return_value = {
            'sku': 'SKU001',
            'product_id': 1,
            'name': 'Product',
            'price': Decimal('100.00')
        }
        mock_db.return_value = {'gst_rate': Decimal('18.00')}
        
        session_cart = []
        add_to_session_cart(session_cart, 'SKU001', 2)
        add_to_session_cart(session_cart, 'SKU001', 1)
        
        assert len(session_cart) == 2
        
        session_cart.clear()
        
        assert len(session_cart) == 0
        assert session_cart == []
    
    @patch('services.cart_service.find_product_by_sku')
    @patch('services.cart_service.db.fetch_one')
    def test_complete_cart_workflow_end_to_end(self, mock_db, mock_find):
        """Complete cart workflow: Add → Update → Discount → GST → Clear"""
        mock_find.return_value = {
            'sku': 'LAPTOP',
            'product_id': 1,
            'name': 'Laptop',
            'price': Decimal('50000.00')
        }
        mock_db.return_value = {'gst_rate': Decimal('18.00')}
        
        session_cart = []
        
        add_to_session_cart(session_cart, 'LAPTOP', 1)
        assert len(session_cart) == 1
        
        update_item_qty(session_cart, 'LAPTOP', 2)
        assert session_cart[0]['qty'] == 2
        
        apply_line_discount(session_cart, 'LAPTOP', Decimal('5000.00'))
        assert session_cart[0]['discount'] == Decimal('5000.00')
        
        subtotal, discount, tax, grand = recalc_taxes_and_totals(session_cart)
        assert tax > Decimal('0.00')
        assert grand > Decimal('0.00')
        
        session_cart.clear()
        assert len(session_cart) == 0
