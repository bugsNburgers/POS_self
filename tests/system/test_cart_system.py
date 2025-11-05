import unittest
from decimal import Decimal
from services import cart_service, db

class TestCartSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Initialize test data
        cls.test_products = [
            ("TEST001", "Test Product 1", "100.00", "18.00"),
            ("TEST002", "Test Product 2", "200.00", "12.00")
        ]
        
        # Insert test products
        for sku, name, price, gst_rate in cls.test_products:
            db.execute("""
                INSERT IGNORE INTO products 
                (sku, name, price, gst_rate, is_active) 
                VALUES (%s, %s, %s, %s, 1)
            """, (sku, name, price, gst_rate))

    def setUp(self):
        # Initialize session cart
        self.session_cart = []

    def test_complete_cart_workflow(self):
        """Test complete cart workflow from adding items to calculating final totals"""
        # Add first item to cart
        item1, _ = cart_service.add_to_session_cart(self.session_cart, "TEST001", 2)
        self.assertEqual(len(self.session_cart), 1)
        self.assertEqual(item1["line_total"], Decimal("200.00"))

        # Add second item to cart
        item2, _ = cart_service.add_to_session_cart(self.session_cart, "TEST002", 1)
        self.assertEqual(len(self.session_cart), 2)
        self.assertEqual(item2["line_total"], Decimal("200.00"))

        # Update quantity of first item
        updated_item = cart_service.update_item_qty(self.session_cart, "TEST001", 3)
        self.assertEqual(updated_item["qty"], 3)
        self.assertEqual(updated_item["line_total"], Decimal("300.00"))

        # Apply discount to second item
        discounted_item = cart_service.apply_line_discount(self.session_cart, "TEST002", Decimal("50.00"))
        self.assertEqual(discounted_item["discount"], Decimal("50.00"))

        # Calculate final totals
        subtotal, discount_total, tax_total, grand_total = cart_service.recalc_taxes_and_totals(self.session_cart)

        # Verify final cart state
        self.assertEqual(len(self.session_cart), 2)
        self.assertEqual(subtotal, Decimal("500.00"))  # (3 * 100) + (1 * 200)
        self.assertEqual(discount_total, Decimal("50.00"))
        self.assertEqual(grand_total, Decimal("522.00"))  # (3 * 100 - 0) * 1.18 + (1 * 200 - 50) * 1.12

    def test_error_handling_workflow(self):
        """Test error handling in complete workflow"""
        # Try adding invalid SKU
        with self.assertRaises(ValueError):
            cart_service.add_to_session_cart(self.session_cart, "INVALID", 1)

        # Try adding valid item with invalid quantity
        with self.assertRaises(ValueError):
            cart_service.add_to_session_cart(self.session_cart, "TEST001", -1)

        # Add valid item then try invalid updates
        cart_service.add_to_session_cart(self.session_cart, "TEST001", 1)
        
        # Try updating with invalid quantity
        with self.assertRaises(ValueError):
            cart_service.update_item_qty(self.session_cart, "TEST001", 0)

        # Try applying negative discount
        with self.assertRaises(ValueError):
            cart_service.apply_line_discount(self.session_cart, "TEST001", Decimal("-10.00"))

    @classmethod
    def tearDownClass(cls):
        # Clean up test data
        for sku, _, _, _ in cls.test_products:
            db.execute("DELETE FROM products WHERE sku = %s", (sku,))

if __name__ == '__main__':
    unittest.main()
