"""
Unit Tests for Logs Service
Tests individual logging functions in isolation
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
from datetime import datetime, timedelta
import json

# Mock streamlit before importing
sys.modules['streamlit'] = MagicMock()

from services import logs_service


class TestGetActivityLogsUnit(unittest.TestCase):
    """Unit tests for get_activity_logs function"""
    
    @patch('services.logs_service.db.fetch_all')
    def test_get_logs_no_filters(self, mock_fetch_all):
        """Test getting logs without any filters"""
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'USER_LOGIN',
                'user': 'cashier1',
                'at': datetime.now(),
                'meta': None
            }
        ]
        
        result = logs_service.get_activity_logs(limit=100)
        
        self.assertEqual(len(result), 1)
        self.assertTrue(mock_fetch_all.called)
    
    @patch('services.logs_service.db.fetch_all')
    def test_get_logs_with_date_filter(self, mock_fetch_all):
        """Test getting logs with date range filter"""
        start_date = datetime.now() - timedelta(days=7)
        end_date = datetime.now()
        
        mock_fetch_all.return_value = []
        
        result = logs_service.get_activity_logs(
            start_date=start_date,
            end_date=end_date,
            limit=100
        )
        
        self.assertTrue(mock_fetch_all.called)
        call_args = mock_fetch_all.call_args
        self.assertIsNotNone(call_args)
    
    @patch('services.logs_service.db.fetch_all')
    def test_get_logs_with_action_filter(self, mock_fetch_all):
        """Test getting logs filtered by action"""
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'PAYMENT_PROCESSED',
                'user': 'cashier1',
                'at': datetime.now(),
                'meta': json.dumps({'amount': 1000.0})
            }
        ]
        
        result = logs_service.get_activity_logs(
            action_filter='PAYMENT',
            limit=100
        )
        
        self.assertEqual(len(result), 1)
        self.assertIn('PAYMENT', result[0]['action'])
    
    @patch('services.logs_service.db.fetch_all')
    def test_get_logs_with_user_filter(self, mock_fetch_all):
        """Test getting logs filtered by user"""
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'USER_LOGIN',
                'user': 'cashier1',
                'at': datetime.now(),
                'meta': None
            }
        ]
        
        result = logs_service.get_activity_logs(
            user_filter='cashier1',
            limit=100
        )
        
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['user'], 'cashier1')
    
    @patch('services.logs_service.db.fetch_all')
    def test_get_logs_with_all_filters(self, mock_fetch_all):
        """Test getting logs with all filters applied"""
        start_date = datetime.now() - timedelta(days=1)
        end_date = datetime.now()
        
        mock_fetch_all.return_value = []
        
        result = logs_service.get_activity_logs(
            start_date=start_date,
            end_date=end_date,
            action_filter='LOGIN',
            user_filter='cashier1',
            limit=50
        )
        
        self.assertTrue(mock_fetch_all.called)


class TestUserActivityUnit(unittest.TestCase):
    """Unit tests for user-specific activity functions"""
    
    @patch('services.logs_service.db.fetch_all')
    def test_get_user_activity(self, mock_fetch_all):
        """Test getting activity for specific user"""
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'USER_LOGIN',
                'user': 'cashier1',
                'at': datetime.now(),
                'meta': None
            }
        ]
        
        result = logs_service.get_user_activity('cashier1', days=7)
        
        self.assertTrue(mock_fetch_all.called)


class TestTransactionLogsUnit(unittest.TestCase):
    """Unit tests for transaction log functions"""
    
    @patch('services.logs_service.db.fetch_all')
    def test_get_recent_transactions(self, mock_fetch_all):
        """Test getting recent transactions"""
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'RECEIPT_CREATED',
                'user': 'cashier1',
                'at': datetime.now(),
                'meta': json.dumps({'receipt_id': 100})
            }
        ]
        
        result = logs_service.get_recent_transactions(limit=50)
        
        self.assertEqual(len(result), 1)
        self.assertIn('RECEIPT_CREATED', result[0]['action'])


class TestSecurityEventsUnit(unittest.TestCase):
    """Unit tests for security event functions"""
    
    @patch('services.logs_service.db.fetch_all')
    def test_get_security_events(self, mock_fetch_all):
        """Test getting security events"""
        mock_fetch_all.return_value = [
            {
                'audit_id': 1,
                'action': 'USER_LOGIN',
                'user': 'admin',
                'at': datetime.now(),
                'meta': json.dumps({'ip': '192.168.1.1'})
            },
            {
                'audit_id': 2,
                'action': 'USER_CREATED',
                'user': 'admin',
                'at': datetime.now(),
                'meta': json.dumps({'new_user': 'cashier3'})
            }
        ]
        
        result = logs_service.get_security_events(days=30)
        
        self.assertEqual(len(result), 2)
        security_actions = [log['action'] for log in result]
        self.assertIn('USER_LOGIN', security_actions)
        self.assertIn('USER_CREATED', security_actions)


class TestExportLogsUnit(unittest.TestCase):
    """Unit tests for log export functions"""
    
    def test_export_logs_csv_single_record(self):
        """Test exporting single log to CSV"""
        logs = [
            {
                'audit_id': 1,
                'action': 'USER_LOGIN',
                'user': 'cashier1',
                'at': datetime(2025, 11, 14, 10, 0, 0),
                'meta': None
            }
        ]
        
        result = logs_service.export_logs_csv(logs)
        
        self.assertIsInstance(result, str)
        self.assertIn('Audit ID', result)
        self.assertIn('USER_LOGIN', result)
        self.assertIn('cashier1', result)
    
    def test_export_logs_csv_multiple_records(self):
        """Test exporting multiple logs to CSV"""
        logs = [
            {
                'audit_id': 1,
                'action': 'USER_LOGIN',
                'user': 'cashier1',
                'at': datetime(2025, 11, 14, 10, 0, 0),
                'meta': None
            },
            {
                'audit_id': 2,
                'action': 'PAYMENT_PROCESSED',
                'user': 'cashier1',
                'at': datetime(2025, 11, 14, 10, 5, 0),
                'meta': json.dumps({'amount': 1000.0})
            }
        ]
        
        result = logs_service.export_logs_csv(logs)
        
        lines = result.strip().split('\n')
        self.assertEqual(len(lines), 3)  # Header + 2 data rows
    
    def test_export_logs_csv_empty(self):
        """Test exporting empty log list"""
        logs = []
        
        result = logs_service.export_logs_csv(logs)
        
        lines = result.strip().split('\n')
        self.assertEqual(len(lines), 1)  # Only header
    
    def test_export_logs_csv_with_metadata(self):
        """Test exporting logs with JSON metadata"""
        logs = [
            {
                'audit_id': 1,
                'action': 'PAYMENT_PROCESSED',
                'user': 'cashier1',
                'at': datetime(2025, 11, 14, 10, 0, 0),
                'meta': json.dumps({'receipt_id': 100, 'amount': 1500.50})
            }
        ]
        
        result = logs_service.export_logs_csv(logs)
        
        self.assertIn('PAYMENT_PROCESSED', result)
        self.assertIn('receipt_id', result)


if __name__ == '__main__':
    unittest.main(verbosity=2)
