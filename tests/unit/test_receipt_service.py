"""
Unit Tests for Receipt Service
Test Cases: TC-011, TC-012
"""
import sys
from unittest.mock import patch, MagicMock, mock_open
import pytest
from services.receipt_service import get_receipt, generate_pdf

# Mock the db module BEFORE importing receipt_service
sys.modules['services.db'] = MagicMock()


class TestGetReceipt:
    """TC-011: Generate receipt PDF"""

    @patch('services.receipt_service.db.fetch_one')
    @patch('services.receipt_service.db.fetch_all')
    def test_get_receipt_success(self, mock_fetch_all, mock_fetch_one):
        """TC-011: Get receipt data successfully"""
        mock_fetch_one.return_value = {
            'receipt_id': 1,
            'total': 118.00,
            'payment_method': 'CASH',
            'created_at': '2025-11-13'
        }
        mock_fetch_all.return_value = [
            {
                'product_id': 1,
                'sku': 'SKU001',
                'name': 'Product 1',
                'qty': 2,
                'price': 50.00
            }
        ]

        receipt, items = get_receipt(1)

        assert receipt is not None
        assert receipt['receipt_id'] == 1
        assert len(items) == 1
        assert items[0]['sku'] == 'SKU001'

    @patch('services.receipt_service.db.fetch_one')
    @patch('services.receipt_service.db.fetch_all')
    def test_get_receipt_with_multiple_items(
            self, mock_fetch_all, mock_fetch_one):
        """TC-011: Receipt with multiple items"""
        mock_fetch_one.return_value = {
            'receipt_id': 2,
            'total': 300.00,
            'payment_method': 'UPI'
        }
        mock_fetch_all.return_value = [
            {'product_id': 1, 'sku': 'SKU001', 'name': 'Item 1', 'qty': 1, 'price': 100.00},
            {'product_id': 2, 'sku': 'SKU002', 'name': 'Item 2', 'qty': 2, 'price': 100.00}
        ]

        receipt, items = get_receipt(2)

        assert len(items) == 2
        assert receipt['total'] == 300.00


class TestGeneratePDF:
    """TC-011: Generate receipt PDF"""

    @patch('services.receipt_service.get_receipt')
    @patch('services.receipt_service.pisa.CreatePDF')
    @patch('builtins.open', new_callable=mock_open)
    def test_generate_pdf_success(
            self,
            mock_file,
            mock_create_pdf,
            mock_get_receipt):  # pylint: disable=unused-argument
        """TC-011: PDF generated successfully"""
        mock_get_receipt.return_value = (
            {'receipt_id': 1, 'total': 118.00, 'payment_method': 'CASH'},
            [{'sku': 'SKU001', 'name': 'Product', 'qty': 1, 'price': 100.00}]
        )
        mock_create_pdf.return_value.err = False

        output_path = generate_pdf(1, output_dir=".")

        assert "receipt_1.pdf" in output_path
        assert mock_file.call_count >= 1  # Template read + PDF write
        mock_create_pdf.assert_called_once()

    @patch('services.receipt_service.get_receipt')
    def test_generate_pdf_receipt_not_found(self, mock_get_receipt):
        """TC-012: Receipt fails if no payment - receipt not found"""
        mock_get_receipt.return_value = (None, [])

        with pytest.raises(ValueError, match="Receipt not found"):
            generate_pdf(999)

    @patch('services.receipt_service.get_receipt')
    @patch('services.receipt_service.pisa.CreatePDF')
    @patch('builtins.open', new_callable=mock_open)
    def test_generate_pdf_with_custom_filename(
            self, mock_file, mock_create_pdf, mock_get_receipt):
        """TC-011: PDF with custom filename"""
        mock_get_receipt.return_value = (
            {'receipt_id': 1, 'total': 200.00},
            [{'sku': 'SKU001', 'name': 'Product', 'qty': 1}]
        )
        mock_create_pdf.return_value.err = False

        output_path = generate_pdf(
            1, output_dir="output", filename="custom.pdf")

        assert "custom.pdf" in output_path
        assert "output" in output_path


class TestReceiptValidation:
    """TC-012: Receipt fails if no payment"""

    @patch('services.receipt_service.db.fetch_one')
    def test_no_receipt_when_payment_not_completed(self, mock_fetch_one):
        """TC-012: Error when trying to get non-existent receipt"""
        mock_fetch_one.return_value = None

        receipt, _ = get_receipt(999)

        assert receipt is None

    @patch('services.receipt_service.get_receipt')
    def test_pdf_generation_fails_without_valid_receipt(
            self, mock_get_receipt):
        """TC-012: Cannot generate PDF without valid receipt"""
        mock_get_receipt.return_value = (None, [])

        with pytest.raises(ValueError, match="Receipt not found"):
            generate_pdf(999)
