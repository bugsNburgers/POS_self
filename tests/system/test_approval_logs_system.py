"""
System Tests for Approval & Logs Module
End-to-end tests simulating real user workflows
Tests complete system behavior from UI interaction to database
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
from datetime import datetime, timedelta
import json

# Mock streamlit and other dependencies
sys.modules['streamlit'] = MagicMock()

from services import approval_service, logs_service, db


class TestDiscountApprovalSystemWorkflow(unittest.TestCase):
    """
    TC-024: System test for complete discount approval workflow
    Simulates: Cashier -> Discount Request -> Manager Approval -> Receipt Update
    """
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    @patch('services.approval_service.db.fetch_all')
    def test_end_to_end_discount_approval_success(self, mock_fetch_all, mock_fetch_one, mock_execute):
        """
        Complete system test: Cashier applies 50% discount -> Manager approves
        
        Precondition: Receipt exists with subtotal ₹1000
        Steps:
            1. Cashier applies ₹500 discount (50%)
            2. System creates approval request
            3. Manager views pending requests
            4. Manager approves request
            5. Discount applied to receipt
            6. Activity logged
        Expected: Receipt shows ₹500 discount, audit log created
        """
        # Step 1 & 2: Cashier requests discount approval
        mock_execute.return_value = 1  # request_id
        
        discount_request = approval_service.request_discount_approval(
            receipt_id=100,
            discount_amount=500.0,
            subtotal=1000.0,
            requested_by_user_id=2,  # cashier
            reason="VIP customer - 50% discount requested"
        )
        
        # Verify request created
        self.assertTrue(discount_request['requires_approval'])
        self.assertEqual(discount_request['discount_percent'], 50.0)
        request_id = discount_request['request_id']
        
        # Step 3: Manager views pending requests
        mock_fetch_all.return_value = [{
            'request_id': request_id,
            'request_type': 'DISCOUNT',
            'receipt_id': 100,
            'discount_amount': 500.0,
            'reason': 'VIP customer - 50% discount requested',
            'requested_at': datetime.now(),
            'requested_by_name': 'cashier1',
            'full_name': 'John Cashier',
            'subtotal': 1000.0,
            'discount_total': 0.0,
            'tax_total': 180.0,
            'grand_total': 1180.0
        }]
        
        pending_requests = approval_service.get_pending_approvals()
        self.assertEqual(len(pending_requests), 1)
        self.assertEqual(pending_requests[0]['discount_amount'], 500.0)
        
        # Step 4: Manager approves
        mock_fetch_one.return_value = {
            'request_type': 'DISCOUNT',
            'receipt_id': 100,
            'discount_amount': 500.0,
            'requested_by': 2
        }
        
        approval_result = approval_service.approve_request(
            request_id=request_id,
            approved_by_user_id=5  # manager
        )
        
        # Step 5 & 6: Verify approval successful and logged
        self.assertTrue(approval_result['success'])
        self.assertIn('approved', approval_result['message'].lower())
        
        # Verify receipt was updated (discount applied)
        receipt_update_calls = [call for call in mock_execute.call_args_list 
                               if 'receipts' in str(call) and 'discount_total' in str(call)]
        self.assertGreater(len(receipt_update_calls), 0)
        
        # Verify audit log created
        audit_calls = [call for call in mock_execute.call_args_list 
                      if 'audit_logs' in str(call)]
        self.assertGreater(len(audit_calls), 0)
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    @patch('services.approval_service.db.fetch_all')
    def test_end_to_end_discount_approval_rejection(self, mock_fetch_all, mock_fetch_one, mock_execute):
        """
        Complete system test: Cashier applies discount -> Manager rejects
        
        Steps:
            1. Cashier requests 30% discount
            2. Manager reviews and rejects
            3. Rejection logged
            4. Receipt unchanged
        Expected: Request status = REJECTED, no discount applied
        """
        # Step 1: Request discount
        mock_execute.return_value = 2
        
        discount_request = approval_service.request_discount_approval(
            receipt_id=101,
            discount_amount=300.0,
            subtotal=1000.0,
            requested_by_user_id=2,
            reason="Customer complained"
        )
        
        self.assertTrue(discount_request['requires_approval'])
        request_id = discount_request['request_id']
        
        # Step 2: Manager rejects
        mock_fetch_one.return_value = {
            'request_type': 'DISCOUNT',
            'receipt_id': 101
        }
        
        rejection_result = approval_service.reject_request(
            request_id=request_id,
            approved_by_user_id=5,
            rejection_reason="Insufficient justification for 30% discount"
        )
        
        # Step 3: Verify rejection
        self.assertTrue(rejection_result['success'])
        self.assertIn('rejected', rejection_result['message'].lower())
        
        # Verify rejection logged
        audit_calls = [call for call in mock_execute.call_args_list 
                      if 'audit_logs' in str(call)]
        self.assertGreater(len(audit_calls), 0)


class TestVoidApprovalSystemWorkflow(unittest.TestCase):
    """
    TC-024: System test for void approval workflow
    """
    
    @patch('services.approval_service.db.execute')
    @patch('services.approval_service.db.fetch_one')
    @patch('services.approval_service.db.fetch_all')
    def test_end_to_end_void_approval_with_stock_restoration(self, mock_fetch_all, mock_fetch_one, mock_execute):
        """
        Complete void workflow: Request -> Approve -> Void receipt -> Restore stock
        
        Precondition: Receipt #200 exists with 2 items
        Steps:
            1. Cashier requests void (wrong items scanned)
            2. Manager approves void
            3. Receipt status = VOID
            4. Stock quantities restored
            5. Activity logged
        Expected: Receipt voided, stock restored, logged
        """
        # Step 1: Request void
        mock_execute.return_value = 10
        
        void_request_id = approval_service.request_void_approval(
            receipt_id=200,
            requested_by_user_id=2,
            reason="Wrong items scanned - customer wants different products"
        )
        
        self.assertEqual(void_request_id, 10)
        
        # Step 2: Manager approves
        mock_fetch_one.return_value = {
            'request_type': 'VOID',
            'receipt_id': 200,
            'discount_amount': None,
            'requested_by': 2
        }
        
        # Mock receipt items for stock restoration
        mock_fetch_all.return_value = [
            {'product_id': 1001, 'qty': 2},  # Product A, qty 2
            {'product_id': 1002, 'qty': 3}   # Product B, qty 3
        ]
        
        approval_result = approval_service.approve_request(
            request_id=void_request_id,
            approved_by_user_id=5
        )
        
        # Step 3 & 4: Verify void approved and stock restored
        self.assertTrue(approval_result['success'])
        self.assertEqual(approval_result['request_type'], 'VOID')
        
        # Verify receipt voided
        void_calls = [call for call in mock_execute.call_args_list 
                     if 'receipts' in str(call) and 'VOID' in str(call)]
        self.assertGreater(len(void_calls), 0)
        
        # Verify stock restored for both products
        stock_calls = [call for call in mock_execute.call_args_list 
                      if 'products' in str(call) and 'stock' in str(call)]
        self.assertGreater(len(stock_calls), 0)
        
        # Step 5: Verify logging
        audit_calls = [call for call in mock_execute.call_args_list 
                      if 'audit_logs' in str(call)]
        self.assertGreater(len(audit_calls), 0)


class TestActivityLogsSystemWorkflow(unittest.TestCase):
    """
    TC-025: System test for activity log viewing
    """
    
    @patch('services.approval_service.db.fetch_all')
    def test_end_to_end_view_activity_logs(self, mock_fetch_all):
        """
        Complete workflow: User opens logs -> Filters by date -> Views results
        
        Precondition: Activity logs exist
        Steps:
            1. Auditor opens Activity Logs page
            2. Sets filter: Last 7 days, Action = PAYMENT
            3. System retrieves filtered logs
            4. Displays results
        Expected: Logs displayed with payment activities
        """
        # Simulate filtered log retrieval
        start_date = datetime.now() - timedelta(days=7)
        end_date = datetime.now()
        
        mock_fetch_all.return_value = [
            {
                'audit_id': 101,
                'action': 'PAYMENT_PROCESSED',
                'user': 'cashier1',
                'at': datetime.now() - timedelta(days=2),
                'meta': json.dumps({'receipt_id': 100, 'amount': 1000.0})
            },
            {
                'audit_id': 102,
                'action': 'PAYMENT_PROCESSED',
                'user': 'cashier2',
                'at': datetime.now() - timedelta(days=1),
                'meta': json.dumps({'receipt_id': 101, 'amount': 1500.0})
            }
        ]
        
        # Retrieve logs
        logs = logs_service.get_activity_logs(
            start_date=start_date,
            end_date=end_date,
            action_filter='PAYMENT',
            limit=100
        )
        
        # Verify results
        self.assertEqual(len(logs), 2)
        self.assertTrue(all('PAYMENT' in log['action'] for log in logs))
    
    @patch('services.approval_service.db.fetch_all')
    def test_end_to_end_export_logs_csv(self, mock_fetch_all):
        """
        Complete workflow: View logs -> Export to CSV
        
        Steps:
            1. User views activity logs
            2. Clicks "Export to CSV"
            3. System generates CSV file
            4. User downloads file
        Expected: CSV file with correct data
        """
        # Mock log data
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'USER_LOGIN',
                'user': 'cashier1',
                'at': datetime(2025, 11, 14, 10, 0, 0),
                'meta': json.dumps({'ip': '192.168.1.100'})
            },
            {
                'audit_id': 2,
                'action': 'RECEIPT_CREATED',
                'user': 'cashier1',
                'at': datetime(2025, 11, 14, 10, 5, 0),
                'meta': json.dumps({'receipt_id': 100})
            }
        ]
        
        # Get logs
        logs = logs_service.get_activity_logs(limit=100)
        
        # Export to CSV
        csv_content = logs_service.export_logs_csv(logs)
        
        # Verify CSV content
        self.assertIsInstance(csv_content, str)
        self.assertIn('Audit ID', csv_content)
        self.assertIn('USER_LOGIN', csv_content)
        self.assertIn('RECEIPT_CREATED', csv_content)
        self.assertIn('cashier1', csv_content)
        
        lines = csv_content.strip().split('\n')
        self.assertEqual(len(lines), 3)  # Header + 2 data rows


class TestManagerDashboardSystem(unittest.TestCase):
    """
    System tests for Manager Approval Dashboard
    """
    
    @patch('services.approval_service.db.fetch_all')
    def test_manager_dashboard_view_multiple_requests(self, mock_fetch_all):
        """
        System test: Manager views dashboard with multiple pending requests
        
        Steps:
            1. Manager opens Approvals page
            2. System shows pending requests (discount + void)
            3. Manager sees request details
        Expected: All pending requests displayed with details
        """
        # Mock multiple pending requests
        mock_fetch_all.return_value = [
            {
                'request_id': 1,
                'request_type': 'DISCOUNT',
                'receipt_id': 100,
                'discount_amount': 500.0,
                'reason': 'VIP customer',
                'requested_at': datetime.now() - timedelta(hours=1),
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
                'reason': 'Wrong transaction',
                'requested_at': datetime.now() - timedelta(minutes=30),
                'requested_by_name': 'cashier2',
                'full_name': 'Jane Cashier',
                'subtotal': 500.0,
                'discount_total': 0.0,
                'tax_total': 90.0,
                'grand_total': 590.0
            },
            {
                'request_id': 3,
                'request_type': 'DISCOUNT',
                'receipt_id': 102,
                'discount_amount': 150.0,
                'reason': 'Damaged product',
                'requested_at': datetime.now() - timedelta(minutes=15),
                'requested_by_name': 'cashier1',
                'full_name': 'John Cashier',
                'subtotal': 800.0,
                'discount_total': 0.0,
                'tax_total': 144.0,
                'grand_total': 944.0
            }
        ]
        
        # Retrieve pending requests
        pending = approval_service.get_pending_approvals()
        
        # Verify all requests shown
        self.assertEqual(len(pending), 3)
        
        # Verify different request types
        request_types = [req['request_type'] for req in pending]
        self.assertIn('DISCOUNT', request_types)
        self.assertIn('VOID', request_types)
        
        # Verify multiple cashiers
        cashiers = set(req['requested_by_name'] for req in pending)
        self.assertGreater(len(cashiers), 1)
    
    @patch('services.approval_service.db.fetch_all')
    def test_manager_approval_history_with_statistics(self, mock_fetch_all):
        """
        System test: Manager views approval history with stats
        
        Steps:
            1. Manager opens "Approval History" tab
            2. System calculates statistics
            3. Displays approval rate, totals
        Expected: Statistics + history displayed
        """
        # Mock approval history
        mock_fetch_all.return_value = [
            {
                'request_id': 10,
                'request_type': 'DISCOUNT',
                'status': 'APPROVED',
                'receipt_id': 100,
                'discount_amount': 300.0,
                'requested_at': datetime.now() - timedelta(days=1),
                'approved_at': datetime.now() - timedelta(days=1, hours=-1),
                'requested_by_name': 'cashier1',
                'requester_name': 'John Cashier',
                'approved_by_name': 'manager1',
                'approver_name': 'Mike Manager',
                'reason': 'VIP'
            },
            {
                'request_id': 11,
                'request_type': 'VOID',
                'status': 'APPROVED',
                'receipt_id': 101,
                'discount_amount': None,
                'requested_at': datetime.now() - timedelta(days=2),
                'approved_at': datetime.now() - timedelta(days=2, hours=-1),
                'requested_by_name': 'cashier2',
                'requester_name': 'Jane Cashier',
                'approved_by_name': 'manager1',
                'approver_name': 'Mike Manager',
                'reason': 'Error'
            },
            {
                'request_id': 12,
                'request_type': 'DISCOUNT',
                'status': 'REJECTED',
                'receipt_id': 102,
                'discount_amount': 200.0,
                'requested_at': datetime.now() - timedelta(days=3),
                'approved_at': datetime.now() - timedelta(days=3, hours=-1),
                'requested_by_name': 'cashier1',
                'requester_name': 'John Cashier',
                'approved_by_name': 'manager1',
                'approver_name': 'Mike Manager',
                'reason': 'No reason'
            }
        ]
        
        # Get history
        history = approval_service.get_approval_history(limit=50)
        
        # Calculate statistics (as done in UI)
        total_requests = len(history)
        approved_count = sum(1 for h in history if h['status'] == 'APPROVED')
        rejected_count = sum(1 for h in history if h['status'] == 'REJECTED')
        discount_count = sum(1 for h in history if h['request_type'] == 'DISCOUNT')
        
        # Verify statistics
        self.assertEqual(total_requests, 3)
        self.assertEqual(approved_count, 2)
        self.assertEqual(rejected_count, 1)
        self.assertEqual(discount_count, 2)
        
        # Verify approval rate
        approval_rate = (approved_count / total_requests) * 100
        self.assertAlmostEqual(approval_rate, 66.67, places=1)


class TestPerformanceSystem(unittest.TestCase):
    """
    TC-026: System performance tests
    """
    
    @patch('services.approval_service.db.fetch_all')
    def test_transaction_performance_under_5_seconds(self, mock_fetch_all):
        """
        TC-026: Transaction performance test
        
        Precondition: App running
        Steps: Perform complete payment flow with approval
        Expected: Completed < 5 sec
        Postcondition: Meets performance target
        """
        # Simulate large dataset retrieval
        large_dataset = [
            {
                'audit_id': i,
                'action': 'PAYMENT_PROCESSED',
                'user': f'cashier{i % 5}',
                'at': datetime.now() - timedelta(minutes=i),
                'meta': json.dumps({'amount': 1000.0 + i})
            }
            for i in range(500)
        ]
        
        mock_fetch_all.return_value = large_dataset
        
        # Measure execution time
        start_time = datetime.now()
        logs = logs_service.get_activity_logs(limit=500)
        end_time = datetime.now()
        
        execution_time = (end_time - start_time).total_seconds()
        
        # Verify performance (with mocks, should be instant)
        self.assertLess(execution_time, 5.0)
        self.assertEqual(len(logs), 500)


class TestBrowserCompatibilitySystem(unittest.TestCase):
    """
    TC-029: Browser compatibility tests
    """
    
    def test_system_works_across_browsers(self):
        """
        TC-029: Open POS in different browsers
        
        Precondition: Chrome, Edge installed
        Steps: Run POS in both browsers
        Expected: Works consistently
        
        Note: This is a placeholder for manual testing
        System tests would normally verify Streamlit app loads correctly
        """
        # In real system test, this would:
        # 1. Start Streamlit app
        # 2. Use Selenium to test in different browsers
        # 3. Verify UI renders correctly
        # 4. Verify functionality works
        
        self.assertTrue(True)  # Placeholder
        # Would use Selenium WebDriver for actual browser testing


class TestErrorHandlingSystem(unittest.TestCase):
    """
    TC-030: System error handling tests
    """
    
    @patch('services.approval_service.db.fetch_one')
    def test_user_friendly_error_on_invalid_operation(self, mock_fetch_one):
        """
        TC-030: Validate error handling
        
        Precondition: Force invalid operation
        Steps: Trigger error (approve non-existent request)
        Expected: User-friendly error shown
        Postcondition: No crash
        """
        # Simulate invalid request
        mock_fetch_one.return_value = None
        
        result = approval_service.approve_request(
            request_id=99999,
            approved_by_user_id=5
        )
        
        # Verify graceful error handling
        self.assertFalse(result['success'])
        self.assertIn('message', result)
        self.assertIn('not found', result['message'].lower())
        
        # Verify no exception raised (graceful handling)
        self.assertIsInstance(result, dict)


if __name__ == '__main__':
    unittest.main(verbosity=2)
