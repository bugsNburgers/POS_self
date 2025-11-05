import unittest
from decimal import Decimal
from services import cart_service, db

class TestCartIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Ensure we have test data in the database
        cls.test_product_sku = "TEST001"
        db.execute("""
            INSERT IGNORE INTO products 
            (sku, name, price, gst_rate, is_active) 
            VALUES (%s, %s, %s, %s, %s)
        """, (cls.test_product_sku, "Test Product", "100.00", "18.00", 1))

    def setUp(self):
        self.session_cart = []

    def test_find_product_integration(self):
        """Test finding product from actual database"""
        product = cart_service.find_product_by_sku(self.test_product_sku)
        self.assertIsNotNone(product)
        self.assertEqual(product["sku"], self.test_product_sku)
        self.assertEqual(product["price"], Decimal("100.00"))

    def test_add_to_cart_database_integration(self):
        """Test adding product from database to cart"""
        item, cart = cart_service.add_to_session_cart(self.session_cart, self.test_product_sku, 2)
        self.assertEqual(item["sku"], self.test_product_sku)
        self.assertEqual(item["unit_price"], Decimal("100.00"))
        self.assertEqual(len(cart), 1)

    def test_cart_tax_calculation_integration(self):
        """Test tax calculation with actual database GST rates"""
        # Add item to cart
        cart_service.add_to_session_cart(self.session_cart, self.test_product_sku, 2)
        
        # Apply discount
        cart_service.apply_line_discount(self.session_cart, self.test_product_sku, Decimal("50.00"))
        
        # Recalculate totals
        subtotal, discount_total, tax_total, grand_total = cart_service.recalc_taxes_and_totals(self.session_cart)
        
        # Verify calculations based on actual database GST rate
        self.assertEqual(subtotal, Decimal("200.00"))
        self.assertEqual(discount_total, Decimal("50.00"))
        self.assertEqual(tax_total, Decimal("27.00"))  # (200-50) * 0.18
        self.assertEqual(grand_total, Decimal("177.00"))

    def test_multiple_items_integration(self):
        """Test handling multiple items with database interaction"""
        # Add first item
        cart_service.add_to_session_cart(self.session_cart, self.test_product_sku, 2)
        
        # Update quantity
        cart_service.update_item_qty(self.session_cart, self.test_product_sku, 3)
        
        # Verify final state
        self.assertEqual(len(self.session_cart), 1)
        self.assertEqual(self.session_cart[0]["qty"], 3)
        self.assertEqual(self.session_cart[0]["line_total"], Decimal("300.00"))

    def test_inactive_product_integration(self):
        """Test handling inactive products from database"""
        # Temporarily deactivate the product
        db.execute(
            "UPDATE products SET is_active = 0 WHERE sku = %s",
            (self.test_product_sku,)
        )
        
        # Try to add inactive product
        with self.assertRaises(ValueError) as context:
            cart_service.add_to_session_cart(self.session_cart, self.test_product_sku, 1)
        
        # Reactivate the product
        db.execute(
            "UPDATE products SET is_active = 1 WHERE sku = %s",
            (self.test_product_sku,)
        )

    @classmethod
    def tearDownClass(cls):
        # Clean up test data
        db.execute("DELETE FROM products WHERE sku = %s", (cls.test_product_sku,))

if __name__ == '__main__':
    unittest.main()
