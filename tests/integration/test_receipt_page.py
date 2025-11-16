import sys
from unittest.mock import MagicMock, patch

# Mock modules
sys.modules['services.db'] = MagicMock()
sys.modules['services.auth_service'] = MagicMock()
sys.modules['streamlit'] = MagicMock()

def test_import_page():
    import importlib.util
    spec = importlib.util.spec_from_file_location('rp', 'pages/3_Receipt.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, '_render_pdf_bytes')

@patch('services.receipt_service.get_receipt')
def test_pdf_render(mock_get_receipt):
    """Test PDF rendering with various data."""
    import importlib.util  # pylint: disable=import-outside-toplevel
    spec = importlib.util.spec_from_file_location('rp', 'pages/3_Receipt.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    
    head = {'receipt_id': 1, 'created_at': '2024-01-01', 'subtotal': 100.0,
            'discount_total': 10.0, 'tax_total': 5.0, 'grand_total': 95.0}
    lines = [{'sku': 'SKU1', 'name': 'P1', 'qty': 2, 'unit_price': 50.0, 'price': 50.0,
              'line_discount': 5.0, 'gst_amount': 2.5, 'line_total': 95.0, 'total': 95.0, 'qty': 2}]
    pmts = [{'method': 'CASH', 'amount': 95.0, 'details': '{}',
             'created_at': '2024-01-01'}]
    
    # Mock get_receipt to return proper data
    mock_get_receipt.return_value = (head, lines)
    
    pdf = mod._render_pdf_bytes(head, lines, pmts)  # pylint: disable=protected-access
    assert isinstance(pdf, bytes) and len(pdf) > 0

@patch('services.receipt_service.get_receipt')
def test_pdf_no_pay(mock_get_receipt):
    """Test PDF rendering without payment data."""
    import importlib.util  # pylint: disable=import-outside-toplevel
    spec = importlib.util.spec_from_file_location('rp', 'pages/3_Receipt.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    
    head = {'receipt_id': 2, 'created_at': '2024-01-02', 'subtotal': 50.0,
            'discount_total': 0.0, 'tax_total': 2.5, 'grand_total': 52.5}
    lines = [{'sku': 'SKU2', 'name': 'P2', 'qty': 1, 'unit_price': 50.0, 'price': 50.0,
              'line_discount': 0.0, 'gst_amount': 2.5, 'line_total': 52.5, 'total': 52.5, 'qty': 1}]
    
    # Mock get_receipt to return proper data
    mock_get_receipt.return_value = (head, lines)
    
    pdf = mod._render_pdf_bytes(head, lines, [])  # pylint: disable=protected-access
    assert isinstance(pdf, bytes) and len(pdf) > 0

