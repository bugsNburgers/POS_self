"""
Unit Tests for Approval Service
Tests individual functions in isolation with mocked dependencies
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
from datetime import datetime
import json

# Mock streamlit before importing
sys.modules['streamlit'] = MagicMock()

from services import approval_service


class TestDiscountApprovalUnit(unittest.TestCase):
    """Unit tests for discount approval functions"""
    
    @patch('services.approval_service.db.execute')
    def test_request_discount_under_threshold(self, mock_execute):
        """Test discount under 10% doesn't require approval"""
        result = approval_service.request_discount_approval(
            receipt_id=100,
            discount_amount=50.0,
            subtotal=1000.0,
            requested_by_user_id=1,
            reason="Small discount"
        )
        
        self.assertFalse(result['requires_approval'])
        self.assertEqual(result['discount_percent'], 5.0)
        self.assertIn('automatically', result['message'].lower())
    
    @patch('services.approval_service.db.execute')
    def test_request_discount_over_threshold(self, mock_execute):
        """Test discount over 10% requires approval"""
        mock_execute.return_value = 1  # request_id
        
        result = approval_service.request_discount_approval(
            receipt_id=100,
            discount_amount=200.0,
            subtotal=1000.0,
            requested_by_user_id=1,
            reason="VIP customer"
        )
        
        self.assertTrue(result['requires_approval'])
        self.assertEqual(result['discount_percent'], 20.0)
        self.assertEqual(result['request_id'], 1)
    
    @patch('services.approval_service.db.execute')
    def test_request_discount_exactly_10_percent(self, mock_execute):
        """Test exactly 10% discount (boundary test)"""
        result = approval_service.request_discount_approval(
            receipt_id=100,
            discount_amount=100.0,
            subtotal=1000.0,
            requested_by_user_id=1,
            reason="Exactly threshold"
        )
        
        # 10% should NOT require approval (<=10%)
        self.assertFalse(result['requires_approval'])
        self.assertEqual(result['discount_percent'], 10.0)
    
    @patch('services.approval_service.db.execute')
    def test_request_discount_zero_amount(self, mock_execute):
        """Test zero discount"""
        result = approval_service.request_discount_approval(
            receipt_id=100,
            discount_amount=0.0,
            subtotal=1000.0,
            requested_by_user_id=1,
            reason="No discount"
        )
        
        self.assertFalse(result['requires_approval'])
        self.assertEqual(result['discount_percent'], 0.0)
    
    @patch('services.approval_service.db.execute')
    def test_request_discount_100_percent(self, mock_execute):
        """Test 100% discount"""
        mock_execute.return_value = 10
        
        result = approval_service.request_discount_approval(
            receipt_id=100,
            discount_amount=1000.0,
            subtotal=1000.0,
            requested_by_user_id=1,
            reason="Full refund"
        )
        
        self.assertTrue(result['requires_approval'])
        self.assertEqual(result['discount_percent'], 100.0)
        self.assertEqual(result['request_id'], 10)


class TestVoidApprovalUnit(unittest.TestCase):
    """Unit tests for void approval functions"""
    
    @patch('services.approval_service.db.execute')
    def test_request_void_approval(self, mock_execute):
        """Test creating void approval request"""
        mock_execute.return_value = 5
        
        request_id = approval_service.request_void_approval(
            receipt_id=200,
            requested_by_user_id=1,
            reason="Wrong items"
        )
        
        self.assertEqual(request_id, 5)
        self.assertTrue(mock_execute.called)
        
        # Verify database call
        call_args = mock_execute.call_args_list[0]
        self.assertIn('VOID', str(call_args))


class TestApproveRequestUnit(unittest.TestCase):
    """Unit tests for approve/reject request functions"""
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    @patch('services.approval_service.db.fetch_all')
    def test_approve_discount_request(self, mock_fetch_all, mock_fetch_one, mock_execute):
        """Test approving a discount request"""
        mock_fetch_one.return_value = {
            'request_type': 'DISCOUNT',
            'receipt_id': 100,
            'discount_amount': 500.0,
            'requested_by': 1
        }
        
        result = approval_service.approve_request(
            request_id=1,
            approved_by_user_id=5
        )
        
        self.assertTrue(result['success'])
        self.assertEqual(result['request_type'], 'DISCOUNT')
        self.assertIn('approved', result['message'].lower())
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    @patch('services.approval_service.db.fetch_all')
    def test_approve_void_request(self, mock_fetch_all, mock_fetch_one, mock_execute):
        """Test approving a void request"""
        mock_fetch_one.return_value = {
            'request_type': 'VOID',
            'receipt_id': 200,
            'discount_amount': None,
            'requested_by': 1
        }
        
        mock_fetch_all.return_value = [
            {'product_id': 1, 'qty': 2},
            {'product_id': 2, 'qty': 1}
        ]
        
        result = approval_service.approve_request(
            request_id=2,
            approved_by_user_id=5
        )
        
        self.assertTrue(result['success'])
        self.assertEqual(result['request_type'], 'VOID')
    
    @patch('services.approval_service.db.fetch_one')
    def test_approve_nonexistent_request(self, mock_fetch_one):
        """Test approving request that doesn't exist"""
        mock_fetch_one.return_value = None
        
        result = approval_service.approve_request(
            request_id=99999,
            approved_by_user_id=5
        )
        
        self.assertFalse(result['success'])
        self.assertIn('not found', result['message'].lower())
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    def test_reject_request(self, mock_fetch_one, mock_execute):
        """Test rejecting a request"""
        mock_fetch_one.return_value = {
            'request_type': 'DISCOUNT',
            'receipt_id': 100
        }
        
        result = approval_service.reject_request(
            request_id=1,
            approved_by_user_id=5,
            rejection_reason="Insufficient justification"
        )
        
        self.assertTrue(result['success'])
        self.assertIn('rejected', result['message'].lower())
    
    @patch('services.approval_service.db.fetch_one')
    def test_reject_nonexistent_request(self, mock_fetch_one):
        """Test rejecting request that doesn't exist"""
        mock_fetch_one.return_value = None
        
        result = approval_service.reject_request(
            request_id=99999,
            approved_by_user_id=5,
            rejection_reason="Test"
        )
        
        self.assertFalse(result['success'])
        self.assertIn('not found', result['message'].lower())


class TestRetrievalFunctionsUnit(unittest.TestCase):
    """Unit tests for data retrieval functions"""
    
    @patch('services.approval_service.db.fetch_all')
    def test_get_pending_approvals(self, mock_fetch_all):
        """Test retrieving pending approvals"""
        mock_fetch_all.return_value = [
            {
                'request_id': 1,
                'request_type': 'DISCOUNT',
                'receipt_id': 100,
                'discount_amount': 500.0,
                'reason': 'VIP',
                'requested_at': datetime.now(),
                'requested_by_name': 'cashier1',
                'full_name': 'John Doe',
                'subtotal': 1000.0,
                'discount_total': 0.0,
                'tax_total': 180.0,
                'grand_total': 1180.0
            }
        ]
        
        result = approval_service.get_pending_approvals()
        
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['request_type'], 'DISCOUNT')
    
    @patch('services.approval_service.db.fetch_all')
    def test_get_approval_history_no_filters(self, mock_fetch_all):
        """Test getting approval history without filters"""
        mock_fetch_all.return_value = [
            {
                'request_id': 1,
                'request_type': 'DISCOUNT',
                'status': 'APPROVED'
            }
        ]
        
        result = approval_service.get_approval_history(limit=50)
        
        self.assertEqual(len(result), 1)
    
    @patch('services.approval_service.db.fetch_all')
    def test_get_approval_history_with_type_filter(self, mock_fetch_all):
        """Test getting approval history filtered by type"""
        mock_fetch_all.return_value = []
        
        result = approval_service.get_approval_history(
            limit=50,
            request_type='DISCOUNT'
        )
        
        self.assertTrue(mock_fetch_all.called)
    
    @patch('services.approval_service.db.fetch_one')
    def test_check_pending_approval_exists(self, mock_fetch_one):
        """Test checking for pending approval when it exists"""
        mock_fetch_one.return_value = {
            'request_id': 1,
            'request_type': 'DISCOUNT',
            'discount_amount': 500.0,
            'status': 'PENDING'
        }
        
        result = approval_service.check_pending_approval(receipt_id=100)
        
        self.assertIsNotNone(result)
        self.assertEqual(result['status'], 'PENDING')
    
    @patch('services.approval_service.db.fetch_one')
    def test_check_pending_approval_none(self, mock_fetch_one):
        """Test checking for pending approval when none exists"""
        mock_fetch_one.return_value = None
        
        result = approval_service.check_pending_approval(receipt_id=100)
        
        self.assertIsNone(result)


class TestManagerOverrideUnit(unittest.TestCase):
    """Unit tests for manager override functions"""
    
    @patch('services.approval_service.db.execute')
    def test_manager_override_discount(self, mock_execute):
        """Test manager applying discount directly"""
        result = approval_service.manager_override_discount(
            receipt_id=300,
            discount_amount=150.0,
            user_id=5,
            reason="Manager discretion"
        )
        
        self.assertTrue(result)
        self.assertTrue(mock_execute.called)
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_all')
    def test_manager_override_void(self, mock_fetch_all, mock_execute):
        """Test manager voiding receipt directly"""
        mock_fetch_all.return_value = [
            {'product_id': 1, 'qty': 3}
        ]
        
        result = approval_service.manager_override_void(
            receipt_id=400,
            user_id=5,
            reason="Manager correction"
        )
        
        self.assertTrue(result)
        self.assertTrue(mock_execute.called)


if __name__ == '__main__':
    unittest.main(verbosity=2)
