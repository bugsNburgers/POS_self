import unittest
from unittest.mock import patch, MagicMock
from decimal import Decimal
from services.cart_service import (
    add_to_session_cart,
    update_item_qty,
    apply_line_discount,
    recalc_taxes_and_totals,
    find_product_by_sku,
    _q2d
)

class TestCartService(unittest.TestCase):
    def setUp(self):
        self.mock_product = {
            "product_id": 1,
            "sku": "TEST001",
            "name": "Test Product",
            "price": "100.00",
            "gst_rate": "18.00",
            "is_active": 1
        }
        self.mock_product2 = {
            "product_id": 2,
            "sku": "TEST002",
            "name": "Test Product 2",
            "price": "200.00",
            "gst_rate": "12.00",
            "is_active": 1
        }
        self.session_cart = []

    def test_quantize_decimal(self):
        """Test decimal quantization function"""
        self.assertEqual(_q2d("10.999"), Decimal("11.00"))
        self.assertEqual(_q2d("10.001"), Decimal("10.00"))
        self.assertEqual(_q2d("10.555"), Decimal("10.56"))

    @patch('services.cart_service.find_product_by_sku')
    def test_add_to_cart_success(self, mock_find_product):
        """Test adding an item to cart successfully"""
        mock_find_product.return_value = self.mock_product
        item, cart = add_to_session_cart(self.session_cart, "TEST001", 2)
        
        self.assertEqual(len(cart), 1)
        self.assertEqual(item["sku"], "TEST001")
        self.assertEqual(item["qty"], 2)
        self.assertEqual(item["unit_price"], Decimal("100.00"))
        self.assertEqual(item["line_total"], Decimal("200.00"))

    @patch('services.cart_service.find_product_by_sku')
    def test_add_to_cart_invalid_sku(self, mock_find_product):
        """Test adding non-existent product to cart"""
        mock_find_product.return_value = None
        with self.assertRaises(ValueError) as context:
            add_to_session_cart(self.session_cart, "INVALID", 1)
        self.assertEqual(str(context.exception), "SKU not found or inactive")

    def test_add_to_cart_invalid_quantity(self):
        """Test adding item with invalid quantity"""
        with self.assertRaises(ValueError) as context:
            add_to_session_cart(self.session_cart, "TEST001", 0)
        self.assertEqual(str(context.exception), "Quantity must be > 0")

    def test_update_quantity_success(self):
        """Test updating item quantity successfully"""
        self.session_cart.append({
            "sku": "TEST001",
            "product_id": 1,
            "name": "Test Product",
            "qty": 1,
            "unit_price": Decimal("100.00"),
            "discount": Decimal("0.00"),
            "gst_amount": Decimal("0.00"),
            "line_total": Decimal("100.00")
        })
        
        updated_item = update_item_qty(self.session_cart, "TEST001", 3)
        self.assertEqual(updated_item["qty"], 3)
        self.assertEqual(updated_item["line_total"], Decimal("300.00"))

    def test_update_quantity_item_not_in_cart(self):
        """Test updating quantity for non-existent cart item"""
        with self.assertRaises(ValueError) as context:
            update_item_qty(self.session_cart, "NOTINCART", 2)
        self.assertEqual(str(context.exception), "Item not in cart")

    def test_apply_discount_success(self):
        """Test applying discount to cart item successfully"""
        self.session_cart.append({
            "sku": "TEST001",
            "product_id": 1,
            "name": "Test Product",
            "qty": 2,
            "unit_price": Decimal("100.00"),
            "discount": Decimal("0.00"),
            "gst_amount": Decimal("0.00"),
            "line_total": Decimal("200.00")
        })
        
        updated_item = apply_line_discount(self.session_cart, "TEST001", Decimal("50.00"))
        self.assertEqual(updated_item["discount"], Decimal("50.00"))
        self.assertEqual(updated_item["line_total"], Decimal("150.00"))

    def test_apply_negative_discount(self):
        """Test applying negative discount"""
        with self.assertRaises(ValueError) as context:
            apply_line_discount(self.session_cart, "TEST001", Decimal("-10.00"))
        self.assertEqual(str(context.exception), "Discount cannot be negative")

    @patch('services.cart_service.db.fetch_one')
    def test_recalc_taxes_and_totals(self, mock_fetch_one):
        """Test recalculating cart totals with taxes"""
        mock_fetch_one.return_value = {"gst_rate": "18.00"}
        
        self.session_cart = [{
            "sku": "TEST001",
            "product_id": 1,
            "name": "Test Product",
            "qty": 2,
            "unit_price": Decimal("100.00"),
            "discount": Decimal("50.00"),
            "gst_amount": Decimal("0.00"),
            "line_total": Decimal("150.00")
        }]
        
        subtotal, discount_total, tax_total, grand_total = recalc_taxes_and_totals(self.session_cart)
        
        self.assertEqual(subtotal, Decimal("200.00"))
        self.assertEqual(discount_total, Decimal("50.00"))
        self.assertEqual(tax_total, Decimal("27.00"))  # (200-50) * 0.18
        self.assertEqual(grand_total, Decimal("177.00"))  # 200 - 50 + 27

    @patch('services.cart_service.db.fetch_one')
    def test_recalc_taxes_multiple_rates(self, mock_fetch_one):
        """Test tax calculation with multiple GST rates"""
        mock_fetch_one.side_effect = [{"gst_rate": "18.00"}, {"gst_rate": "12.00"}]
        
        self.session_cart = [
            {
                "sku": "TEST001",
                "product_id": 1,
                "name": "Test Product",
                "qty": 2,
                "unit_price": Decimal("100.00"),
                "discount": Decimal("50.00"),
                "gst_amount": Decimal("0.00"),
                "line_total": Decimal("150.00")
            },
            {
                "sku": "TEST002",
                "product_id": 2,
                "name": "Test Product 2",
                "qty": 1,
                "unit_price": Decimal("200.00"),
                "discount": Decimal("20.00"),
                "gst_amount": Decimal("0.00"),
                "line_total": Decimal("180.00")
            }
        ]
        
        subtotal, discount_total, tax_total, grand_total = recalc_taxes_and_totals(self.session_cart)
        
        self.assertEqual(subtotal, Decimal("400.00"))  # (2*100) + (1*200)
        self.assertEqual(discount_total, Decimal("70.00"))  # 50 + 20
        self.assertEqual(tax_total, Decimal("48.60"))  # (150*0.18) + (180*0.12)
        self.assertEqual(grand_total, Decimal("378.60"))  # 400 - 70 + 48.60

    def test_quantize_decimal_rounding_up(self):
        """Test decimal rounding up"""
        self.assertEqual(_q2d("10.999"), Decimal("11.00"))
        self.assertEqual(_q2d("10.995"), Decimal("11.00"))
        self.assertEqual(_q2d("10.996"), Decimal("11.00"))

    def test_quantize_decimal_rounding_down(self):
        """Test decimal rounding down"""
        self.assertEqual(_q2d("10.001"), Decimal("10.00"))
        self.assertEqual(_q2d("10.004"), Decimal("10.00"))
        self.assertEqual(_q2d("10.002"), Decimal("10.00"))

    def test_update_quantity_zero(self):
        """Test updating quantity to zero"""
        self.session_cart.append({
            "sku": "TEST001",
            "qty": 1,
            "unit_price": Decimal("100.00"),
            "discount": Decimal("0.00"),
            "gst_amount": Decimal("0.00"),
            "line_total": Decimal("100.00")
        })
        
        with self.assertRaises(ValueError) as context:
            update_item_qty(self.session_cart, "TEST001", 0)
        self.assertEqual(str(context.exception), "Quantity must be > 0")

    def test_update_quantity_negative(self):
        """Test updating quantity to negative value"""
        self.session_cart.append({
            "sku": "TEST001",
            "qty": 1,
            "unit_price": Decimal("100.00"),
            "discount": Decimal("0.00"),
            "gst_amount": Decimal("0.00"),
            "line_total": Decimal("100.00")
        })
        
        with self.assertRaises(ValueError) as context:
            update_item_qty(self.session_cart, "TEST001", -1)
        self.assertEqual(str(context.exception), "Quantity must be > 0")

    def test_apply_excessive_discount(self):
        """Test applying discount that exceeds line amount"""
        self.session_cart.append({
            "sku": "TEST001",
            "qty": 1,
            "unit_price": Decimal("100.00"),
            "discount": Decimal("0.00"),
            "gst_amount": Decimal("0.00"),
            "line_total": Decimal("100.00")
        })
        
        with self.assertRaises(ValueError) as context:
            apply_line_discount(self.session_cart, "TEST001", Decimal("150.00"))
        self.assertEqual(str(context.exception), "Discount exceeds line amount")

    @patch('services.cart_service.find_product_by_sku')
    def test_add_inactive_product(self, mock_find_product):
        """Test adding an inactive product"""
        mock_find_product.return_value = None  # Simulating inactive product not being found
        
        with self.assertRaises(ValueError) as context:
            add_to_session_cart(self.session_cart, "TEST001", 1)
        self.assertEqual(str(context.exception), "SKU not found or inactive")

if __name__ == '__main__':
    unittest.main()
