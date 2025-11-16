"""
Integration Tests for Approval & Logs Module
Tests interaction between approval_service and logs_service
Tests database integration with mocked DB layer
"""

import unittest
from unittest.mock import Mock, patch, MagicMock, call
import sys
from datetime import datetime, timedelta
import json

# Mock streamlit before importing
sys.modules['streamlit'] = MagicMock()

from services import approval_service, logs_service


class TestDiscountApprovalWorkflowIntegration(unittest.TestCase):
    """Integration tests for complete discount approval workflow"""
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    @patch('services.approval_service.db.fetch_all')
    def test_complete_discount_approval_flow(self, mock_fetch_all, mock_fetch_one, mock_execute):
        """
        Test complete flow: Request -> Manager approves -> Logs created
        TC-024: Approval flow integration test
        """
        # Step 1: Cashier requests discount approval
        mock_execute.return_value = 1
        
        request_result = approval_service.request_discount_approval(
            receipt_id=100,
            discount_amount=500.0,
            subtotal=1000.0,
            requested_by_user_id=2,
            reason="VIP customer request"
        )
        
        self.assertTrue(request_result['requires_approval'])
        request_id = request_result['request_id']
        
        # Step 2: Manager approves the request
        mock_fetch_one.return_value = {
            'request_type': 'DISCOUNT',
            'receipt_id': 100,
            'discount_amount': 500.0,
            'requested_by': 2
        }
        
        approval_result = approval_service.approve_request(
            request_id=request_id,
            approved_by_user_id=5
        )
        
        self.assertTrue(approval_result['success'])
        self.assertEqual(approval_result['request_type'], 'DISCOUNT')
        
        # Verify audit logs were created
        audit_calls = [call for call in mock_execute.call_args_list 
                      if 'audit_logs' in str(call)]
        self.assertGreater(len(audit_calls), 0)
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    def test_complete_discount_rejection_flow(self, mock_fetch_one, mock_execute):
        """
        Test complete flow: Request -> Manager rejects -> Logs created
        """
        # Step 1: Request discount
        mock_execute.return_value = 2
        
        request_result = approval_service.request_discount_approval(
            receipt_id=101,
            discount_amount=300.0,
            subtotal=1000.0,
            requested_by_user_id=2,
            reason="Customer complained"
        )
        
        self.assertTrue(request_result['requires_approval'])
        request_id = request_result['request_id']
        
        # Step 2: Manager rejects
        mock_fetch_one.return_value = {
            'request_type': 'DISCOUNT',
            'receipt_id': 101
        }
        
        rejection_result = approval_service.reject_request(
            request_id=request_id,
            approved_by_user_id=5,
            rejection_reason="Insufficient justification"
        )
        
        self.assertTrue(rejection_result['success'])
        
        # Verify database calls included audit logging
        audit_calls = [call for call in mock_execute.call_args_list 
                      if 'audit_logs' in str(call)]
        self.assertGreater(len(audit_calls), 0)


class TestVoidApprovalWorkflowIntegration(unittest.TestCase):
    """Integration tests for void approval workflow"""
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    @patch('services.approval_service.db.fetch_all')
    def test_complete_void_approval_flow(self, mock_fetch_all, mock_fetch_one, mock_execute):
        """
        Test complete void flow: Request -> Approve -> Stock restored -> Logs created
        """
        # Step 1: Request void
        mock_execute.return_value = 10
        
        request_id = approval_service.request_void_approval(
            receipt_id=200,
            requested_by_user_id=2,
            reason="Wrong items scanned"
        )
        
        self.assertEqual(request_id, 10)
        
        # Step 2: Manager approves void
        mock_fetch_one.return_value = {
            'request_type': 'VOID',
            'receipt_id': 200,
            'discount_amount': None,
            'requested_by': 2
        }
        
        # Mock items for stock restoration
        mock_fetch_all.return_value = [
            {'product_id': 1, 'qty': 2},
            {'product_id': 2, 'qty': 3}
        ]
        
        approval_result = approval_service.approve_request(
            request_id=request_id,
            approved_by_user_id=5
        )
        
        self.assertTrue(approval_result['success'])
        self.assertEqual(approval_result['request_type'], 'VOID')
        
        # Verify stock was restored (execute called for stock updates)
        execute_calls = mock_execute.call_args_list
        stock_update_calls = [call for call in execute_calls 
                             if 'products' in str(call) and 'stock + %s' in str(call)]
        self.assertGreater(len(stock_update_calls), 0)


class TestApprovalAndLogsQueryIntegration(unittest.TestCase):
    """Integration tests for querying approvals and logs together"""
    
    @patch('services.approval_service.db.fetch_all')
    def test_get_pending_approvals_and_recent_logs(self, mock_fetch_all):
        """
        Test retrieving pending approvals alongside recent activity logs
        """
        # First call: get pending approvals
        mock_fetch_all.return_value = [
            {
                'request_id': 1,
                'request_type': 'DISCOUNT',
                'receipt_id': 100,
                'discount_amount': 500.0,
                'reason': 'VIP',
                'requested_at': datetime.now(),
                'requested_by_name': 'cashier1',
                'full_name': 'John Cashier',
                'subtotal': 1000.0,
                'discount_total': 0.0,
                'tax_total': 180.0,
                'grand_total': 1180.0
            }
        ]
        
        pending = approval_service.get_pending_approvals()
        self.assertEqual(len(pending), 1)
        
        # Second call: get recent logs
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'DISCOUNT_APPROVAL_REQUESTED',
                'user': 'user_1',
                'at': datetime.now(),
                'meta': json.dumps({'request_id': 1, 'receipt_id': 100})
            }
        ]
        
        logs = logs_service.get_activity_logs(
            action_filter='DISCOUNT',
            limit=50
        )
        
        self.assertEqual(len(logs), 1)
        self.assertIn('DISCOUNT', logs[0]['action'])
    
    @patch('services.approval_service.db.fetch_all')
    def test_approval_history_matches_audit_logs(self, mock_fetch_all):
        """
        Test that approval history corresponds to audit log entries
        """
        # Get approval history
        mock_fetch_all.return_value = [
            {
                'request_id': 5,
                'request_type': 'DISCOUNT',
                'status': 'APPROVED',
                'receipt_id': 100,
                'discount_amount': 300.0,
                'requested_at': datetime.now() - timedelta(hours=2),
                'approved_at': datetime.now() - timedelta(hours=1),
                'requested_by_name': 'cashier1',
                'requester_name': 'John Cashier',
                'approved_by_name': 'manager1',
                'approver_name': 'Mike Manager',
                'reason': 'VIP customer'
            }
        ]
        
        history = approval_service.get_approval_history(
            limit=50,
            status='APPROVED'
        )
        
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['status'], 'APPROVED')


class TestManagerOverrideIntegration(unittest.TestCase):
    """Integration tests for manager override functionality"""
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_all')
    def test_manager_override_creates_logs(self, mock_fetch_all, mock_execute):
        """
        Test that manager overrides create appropriate audit logs
        """
        # Manager applies discount directly
        result = approval_service.manager_override_discount(
            receipt_id=300,
            discount_amount=150.0,
            user_id=5,
            reason="Manager discretion"
        )
        
        self.assertTrue(result)
        
        # Verify audit log was created
        audit_calls = [call for call in mock_execute.call_args_list 
                      if 'audit_logs' in str(call)]
        self.assertGreater(len(audit_calls), 0)
        
        # Verify log contains override action
        log_call = audit_calls[0]
        self.assertIn('MANAGER_DISCOUNT_OVERRIDE', str(log_call))


class TestConcurrentApprovalRequests(unittest.TestCase):
    """Integration tests for handling multiple concurrent approval requests"""
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_all')
    def test_multiple_pending_requests_same_receipt(self, mock_fetch_all, mock_execute):
        """
        Test handling multiple approval requests for same receipt
        """
        receipt_id = 100
        
        # Create first request
        mock_execute.return_value = 1
        request1 = approval_service.request_discount_approval(
            receipt_id=receipt_id,
            discount_amount=200.0,
            subtotal=1000.0,
            requested_by_user_id=2,
            reason="First request"
        )
        
        # Create second request (void)
        mock_execute.return_value = 2
        request2 = approval_service.request_void_approval(
            receipt_id=receipt_id,
            requested_by_user_id=2,
            reason="Changed mind, void instead"
        )
        
        # Both should be created
        self.assertEqual(request1['request_id'], 1)
        self.assertEqual(request2, 2)
    
    @patch('services.approval_service.db.fetch_all')
    def test_retrieve_multiple_pending_requests(self, mock_fetch_all):
        """
        Test retrieving multiple pending approval requests
        """
        mock_fetch_all.return_value = [
            {
                'request_id': 1,
                'request_type': 'DISCOUNT',
                'receipt_id': 100,
                'discount_amount': 500.0,
                'reason': 'VIP',
                'requested_at': datetime.now(),
                'requested_by_name': 'cashier1',
                'full_name': 'John Cashier',
                'subtotal': 1000.0,
                'discount_total': 0.0,
                'tax_total': 180.0,
                'grand_total': 1180.0
            },
            {
                'request_id': 2,
                'request_type': 'VOID',
                'receipt_id': 101,
                'discount_amount': None,
                'reason': 'Wrong items',
                'requested_at': datetime.now(),
                'requested_by_name': 'cashier2',
                'full_name': 'Jane Cashier',
                'subtotal': 500.0,
                'discount_total': 0.0,
                'tax_total': 90.0,
                'grand_total': 590.0
            }
        ]
        
        pending = approval_service.get_pending_approvals()
        
        self.assertEqual(len(pending), 2)
        request_types = [p['request_type'] for p in pending]
        self.assertIn('DISCOUNT', request_types)
        self.assertIn('VOID', request_types)


class TestSecurityEventLogging(unittest.TestCase):
    """Integration tests for security event logging during approvals"""
    
    @patch('services.approval_service.db.fetch_all')
    def test_approval_requests_in_security_logs(self, mock_fetch_all):
        """
        Test that approval requests appear in security event logs
        """
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'DISCOUNT_APPROVAL_REQUESTED',
                'user': 'cashier1',
                'at': datetime.now(),
                'meta': json.dumps({'request_id': 1, 'receipt_id': 100})
            },
            {
                'audit_id': 2,
                'action': 'VOID_APPROVAL_REQUESTED',
                'user': 'cashier2',
                'at': datetime.now(),
                'meta': json.dumps({'request_id': 2, 'receipt_id': 101})
            }
        ]
        
        security_events = logs_service.get_security_events(days=30)
        
        self.assertEqual(len(security_events), 2)
        actions = [event['action'] for event in security_events]
        self.assertIn('DISCOUNT_APPROVAL_REQUESTED', actions)
        self.assertIn('VOID_APPROVAL_REQUESTED', actions)


if __name__ == '__main__':
    unittest.main(verbosity=2)
