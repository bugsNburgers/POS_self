
import sys
from unittest.mock import patch, MagicMock, mock_open

sys.modules['services.db'] = MagicMock()

from services.receipt_service import get_receipt, generate_pdf  # pylint: disable=wrong-import-position


class TestReceiptIntegration:
    """Integration tests for receipt module."""

    @patch('services.receipt_service.db.fetch_one')
    @patch('services.receipt_service.db.fetch_all')
    @patch('services.receipt_service.pisa.CreatePDF')
    @patch('builtins.open', new_callable=mock_open)
    def test_complete_receipt_generation_flow(
            self, mock_file, mock_pdf, mock_fetch_all, mock_fetch_one
    ):  # pylint: disable=unused-argument
        """TC-011: Complete flow from payment to PDF generation"""
        # Mock database queries
        mock_fetch_one.return_value = {
            'receipt_id': 1,
            'total': 236.00,
            'subtotal': 200.00,
            'tax': 36.00,
            'payment_method': 'CASH',
            'payment_amount': 250.00,
            'change_amount': 14.00
        }

        mock_fetch_all.return_value = [
            {
                'product_id': 1,
                'sku': 'SKU001',
                'name': 'Laptop',
                'qty': 1,
                'price': 100.00,
                'line_total': 118.00
            },
            {
                'product_id': 2,
                'sku': 'SKU002',
                'name': 'Mouse',
                'qty': 1,
                'price': 100.00,
                'line_total': 118.00
            }
        ]
        mock_pdf.return_value.err = False

        # Get receipt data
        receipt, items = get_receipt(1)
        assert receipt['receipt_id'] == 1
        assert len(items) == 2

        # Generate PDF
        pdf_path = generate_pdf(1)
        assert "receipt_1.pdf" in pdf_path

        # Verify PDF creation was called
        mock_pdf.assert_called_once()
