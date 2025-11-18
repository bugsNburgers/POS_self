-- ============================================================================
-- POS Database Schema - Complete (Sprint 1 + Sprint 2)
-- ============================================================================

DROP DATABASE IF EXISTS pos_db;
CREATE DATABASE pos_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE pos_db;

-- ============================================================================
-- SPRINT 1 TABLES
-- ============================================================================

-- PRODUCTS (Updated for Sprint 2 with low_stock_threshold)
CREATE TABLE products (
  product_id INT AUTO_INCREMENT PRIMARY KEY,
  sku VARCHAR(64) UNIQUE NOT NULL,
  name VARCHAR(200) NOT NULL,
  price DECIMAL(10,2) NOT NULL,
  gst_rate DECIMAL(4,2) NOT NULL DEFAULT 18.00,
  stock INT NOT NULL DEFAULT 0,
  low_stock_threshold INT NOT NULL DEFAULT 10,
  is_active TINYINT(1) NOT NULL DEFAULT 1
);

-- RECEIPT (sale header)
CREATE TABLE receipts (
  receipt_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  receipt_uuid CHAR(36) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  subtotal DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  discount_total DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  tax_total DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  grand_total DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  status ENUM('OPEN','PAID','VOID') DEFAULT 'OPEN'
);

-- RECEIPT ITEMS
CREATE TABLE receipt_items (
  item_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  receipt_id BIGINT NOT NULL,
  product_id INT NOT NULL,
  qty INT NOT NULL,
  unit_price DECIMAL(10,2) NOT NULL,
  line_discount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
  gst_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
  line_total DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  CONSTRAINT fk_receipt_items_receipt FOREIGN KEY (receipt_id) REFERENCES receipts(receipt_id) ON DELETE CASCADE,
  CONSTRAINT fk_receipt_items_product FOREIGN KEY (product_id) REFERENCES products(product_id)
);

-- PAYMENTS
CREATE TABLE payments (
  payment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  receipt_id BIGINT NOT NULL,
  method ENUM('CASH','CARD','UPI') NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  details JSON NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_payments_receipt FOREIGN KEY (receipt_id) REFERENCES receipts(receipt_id) ON DELETE CASCADE
);

-- RETURNS
CREATE TABLE returns (
  return_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  original_receipt_id BIGINT NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  refund_total DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  note VARCHAR(255),
  CONSTRAINT fk_returns_receipt FOREIGN KEY (original_receipt_id) REFERENCES receipts(receipt_id)
);

-- RETURN ITEMS
CREATE TABLE return_items (
  return_item_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  return_id BIGINT NOT NULL,
  product_id INT NOT NULL,
  qty INT NOT NULL,
  unit_price DECIMAL(10,2) NOT NULL,
  refund_amount DECIMAL(12,2) NOT NULL,
  CONSTRAINT fk_return_items_return FOREIGN KEY (return_id) REFERENCES returns(return_id) ON DELETE CASCADE,
  CONSTRAINT fk_return_items_product FOREIGN KEY (product_id) REFERENCES products(product_id)
);

-- EXCHANGES
CREATE TABLE exchanges (
  exchange_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  return_id BIGINT NOT NULL,
  new_receipt_id BIGINT NOT NULL,
  delta_due DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_exchanges_return FOREIGN KEY (return_id) REFERENCES returns(return_id),
  CONSTRAINT fk_exchanges_receipt FOREIGN KEY (new_receipt_id) REFERENCES receipts(receipt_id)
);

-- AUDIT LOG
CREATE TABLE audit_logs (
  audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  action VARCHAR(100) NOT NULL,
  user VARCHAR(50),
  at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  meta JSON
);

-- ============================================================================
-- SPRINT 2 TABLES
-- ============================================================================

-- ROLES
CREATE TABLE roles (
  role_id INT AUTO_INCREMENT PRIMARY KEY,
  role_name VARCHAR(50) UNIQUE NOT NULL,
  description VARCHAR(200),
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- USERS
CREATE TABLE users (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) UNIQUE NOT NULL,
  password VARCHAR(255) NOT NULL,
  role_id INT NOT NULL,
  full_name VARCHAR(100),
  is_active TINYINT(1) DEFAULT 1,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  last_login DATETIME,
  FOREIGN KEY (role_id) REFERENCES roles(role_id)
);

-- APPROVAL REQUESTS
CREATE TABLE approval_requests (
  request_id INT AUTO_INCREMENT PRIMARY KEY,
  request_type VARCHAR(50) NOT NULL,
  requested_by INT NOT NULL,
  approved_by INT,
  receipt_id BIGINT,
  discount_amount DECIMAL(10,2),
  reason TEXT,
  status VARCHAR(20) DEFAULT 'PENDING',
  requested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  approved_at DATETIME,
  FOREIGN KEY (requested_by) REFERENCES users(user_id),
  FOREIGN KEY (approved_by) REFERENCES users(user_id),
  FOREIGN KEY (receipt_id) REFERENCES receipts(receipt_id)
);

-- STOCK ALERTS
CREATE TABLE stock_alerts (
  alert_id INT AUTO_INCREMENT PRIMARY KEY,
  product_id INT NOT NULL,
  alert_type VARCHAR(20) DEFAULT 'LOW_STOCK',
  current_stock INT NOT NULL,
  threshold INT NOT NULL,
  status VARCHAR(20) DEFAULT 'ACTIVE',
  is_resolved TINYINT(1) DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  resolved_at DATETIME,
  FOREIGN KEY (product_id) REFERENCES products(product_id)
);

-- STOCK UPDATES
CREATE TABLE stock_updates (
  update_id INT AUTO_INCREMENT PRIMARY KEY,
  product_id INT NOT NULL,
  old_stock INT NOT NULL,
  new_stock INT NOT NULL,
  updated_by INT,
  update_type VARCHAR(50) DEFAULT 'MANUAL',
  notes TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (product_id) REFERENCES products(product_id),
  FOREIGN KEY (updated_by) REFERENCES users(user_id)
);

-- PERFORMANCE LOGS
CREATE TABLE performance_logs (
  log_id INT AUTO_INCREMENT PRIMARY KEY,
  transaction_type VARCHAR(100) NOT NULL,
  receipt_id BIGINT,
  duration_ms INT NOT NULL,
  status VARCHAR(20) DEFAULT 'SUCCESS',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (receipt_id) REFERENCES receipts(receipt_id)
);

-- ERROR LOGS
CREATE TABLE error_logs (
  error_id INT AUTO_INCREMENT PRIMARY KEY,
  error_type VARCHAR(50) NOT NULL,
  error_message TEXT NOT NULL,
  stack_trace TEXT,
  severity VARCHAR(20) DEFAULT 'medium',
  user_id INT,
  receipt_id BIGINT,
  page_name VARCHAR(100),
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  is_resolved TINYINT(1) DEFAULT 0,
  FOREIGN KEY (user_id) REFERENCES users(user_id),
  FOREIGN KEY (receipt_id) REFERENCES receipts(receipt_id)
);

-- ========================================
-- INDEXES
-- ========================================
CREATE INDEX idx_receipts_created_at ON receipts(created_at);
CREATE INDEX idx_payments_receipt ON payments(receipt_id);
CREATE INDEX idx_return_original ON returns(original_receipt_id);
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_approval_requests_status ON approval_requests(status);
CREATE INDEX idx_stock_alerts_status ON stock_alerts(status);
CREATE INDEX idx_performance_logs_created_at ON performance_logs(created_at);
CREATE INDEX idx_error_logs_created_at ON error_logs(created_at);

-- ============================================================================
-- SAMPLE DATA - SPRINT 1
-- ============================================================================

INSERT INTO products (sku, name, price, gst_rate, stock) VALUES
('SKU1001', 'Amul Milk 1L', 60.00, 5.00, 100),
('SKU1002', 'Bread Loaf', 45.00, 5.00, 80),
('SKU1003', 'Parle-G Biscuit Pack', 30.00, 12.00, 200),
('SKU1004', 'Dove Soap', 75.00, 18.00, 150),
('SKU1005', 'Surf Excel 1kg', 120.00, 18.00, 50);


INSERT INTO receipts (receipt_uuid, subtotal, discount_total, tax_total, grand_total, status) VALUES
(UUID(), 300.00, 0.00, 15.00, 315.00, 'PAID'),
(UUID(), 150.00, 10.00, 7.00, 147.00, 'PAID'),
(UUID(), 75.00, 0.00, 9.00, 84.00, 'PAID'),
(UUID(), 500.00, 25.00, 45.00, 520.00, 'PAID'),
(UUID(), 250.00, 0.00, 30.00, 280.00, 'PAID');


INSERT INTO receipt_items (receipt_id, product_id, qty, unit_price, gst_amount, line_total) VALUES
(1, 1, 2, 60.00, 6.00, 126.00),
(1, 3, 2, 30.00, 3.60, 63.60),
(2, 4, 1, 75.00, 9.00, 84.00),
(3, 2, 3, 45.00, 6.75, 141.75),
(4, 5, 2, 120.00, 21.60, 261.60);

INSERT INTO payments (receipt_id, method, amount, details) VALUES
(1, 'CASH', 315.00, JSON_OBJECT('note','Paid in cash')),
(2, 'UPI', 147.00, JSON_OBJECT('transaction_id','UPI12345')),
(3, 'CARD', 84.00, JSON_OBJECT('card_no','XXXX-1234')),
(4, 'CASH', 520.00, JSON_OBJECT('note','Customer paid full amount')),
(5, 'UPI', 280.00, JSON_OBJECT('transaction_id','UPI67890'));

INSERT INTO returns (original_receipt_id, refund_total, note) VALUES
(1, 63.60, 'Customer returned Parle-G'),
(3, 45.00, 'Partial refund for damaged bread'),
(4, 120.00, 'Return of Surf Excel'),
(2, 84.00, 'Full refund'),
(5, 75.00, 'Exchange initiated');

INSERT INTO return_items (return_id, product_id, qty, unit_price, refund_amount) VALUES
(1, 3, 2, 30.00, 60.00),
(2, 2, 1, 45.00, 45.00),
(3, 5, 1, 120.00, 120.00),
(4, 4, 1, 75.00, 75.00),
(5, 1, 1, 60.00, 60.00);

INSERT INTO exchanges (return_id, new_receipt_id, delta_due) VALUES
(5, 2, 15.00),
(3, 1, -45.00),
(1, 4, 10.00),
(4, 5, 0.00),
(2, 3, -20.00);

INSERT INTO audit_logs (action, user, meta) VALUES
('RECEIPT_CREATED', 'cashier1', JSON_OBJECT('receipt_id', 1)),
('PAYMENT_PROCESSED', 'cashier1', JSON_OBJECT('receipt_id', 1, 'method', 'CASH')),
('RETURN_CREATED', 'cashier1', JSON_OBJECT('return_id', 1)),
('EXCHANGE_CREATED', 'cashier1', JSON_OBJECT('exchange_id', 1)),
('STOCK_UPDATED', 'system', JSON_OBJECT('product_id', 5, 'change', '+1'));

-- ============================================================================
-- SAMPLE DATA - SPRINT 2
-- ============================================================================

-- Insert Roles
INSERT INTO roles (role_name, description) VALUES
('MANAGER', 'Full system access including user management and approvals'),
('CASHIER', 'Point of sale operations only'),
('AUDITOR', 'Read-only access to audit logs and reports');

-- Insert Default Users (plain text passwords)
INSERT INTO users (username, password, role_id, full_name) VALUES
('manager', 'password123', 1, 'Store Manager'),
('cashier', 'password123', 2, 'Front Desk Cashier'),
('auditor', 'password123', 3, 'System Auditor');

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

SELECT SUM(grand_total) AS total_sales FROM receipts WHERE status='PAID';

SELECT sku, name, stock FROM products;

SELECT r.return_id, p.sku, ri.refund_amount FROM return_items ri 
JOIN products p ON ri.product_id=p.product_id 
JOIN returns r ON r.return_id=ri.return_id;

SELECT * FROM audit_logs ORDER BY at DESC;

SELECT * FROM payments;
