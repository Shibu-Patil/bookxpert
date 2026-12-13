-- Sales & Inventory System — MySQL schema (run on your hosted MySQL, or let the API create tables on boot)
CREATE DATABASE IF NOT EXISTS sales_inventory CHARACTER SET utf8mb4;
USE sales_inventory;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(120) NOT NULL,
  email VARCHAR(255) UNIQUE NOT NULL, password_hash VARCHAR(255) NOT NULL,
  role ENUM('manager','sales') NOT NULL DEFAULT 'sales',
  is_active TINYINT(1) NOT NULL DEFAULT 1, created_at DATETIME DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS customers (
  id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(120) NOT NULL,
  email VARCHAR(255), phone VARCHAR(50), address TEXT,
  created_by INT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (created_by) REFERENCES users(id));

CREATE TABLE IF NOT EXISTS products (
  id INT AUTO_INCREMENT PRIMARY KEY, sku VARCHAR(64) UNIQUE NOT NULL, name VARCHAR(200) NOT NULL,
  description TEXT, price DECIMAL(12,2) NOT NULL DEFAULT 0, stock INT NOT NULL DEFAULT 0,
  reorder_level INT NOT NULL DEFAULT 5, is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS orders (
  id INT AUTO_INCREMENT PRIMARY KEY, order_no VARCHAR(32) UNIQUE NOT NULL,
  customer_id INT NOT NULL, created_by INT NOT NULL,
  status ENUM('confirmed','pending_approval','approved','rejected','cancelled') NOT NULL DEFAULT 'pending_approval',
  subtotal DECIMAL(12,2) NOT NULL DEFAULT 0, total DECIMAL(12,2) NOT NULL DEFAULT 0, notes TEXT,
  approved_by INT NULL, approved_at DATETIME NULL, rejection_reason TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (customer_id) REFERENCES customers(id), FOREIGN KEY (created_by) REFERENCES users(id),
  FOREIGN KEY (approved_by) REFERENCES users(id), INDEX idx_orders_status (status));

CREATE TABLE IF NOT EXISTS order_items (
  id INT AUTO_INCREMENT PRIMARY KEY, order_id INT NOT NULL, product_id INT NOT NULL,
  quantity INT NOT NULL, unit_price DECIMAL(12,2) NOT NULL, line_total DECIMAL(12,2) NOT NULL,
  FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
  FOREIGN KEY (product_id) REFERENCES products(id));

CREATE TABLE IF NOT EXISTS inventory_transactions (
  id INT AUTO_INCREMENT PRIMARY KEY, product_id INT NOT NULL, order_id INT NULL,
  type VARCHAR(32) NOT NULL, delta INT NOT NULL, stock_before INT NOT NULL, stock_after INT NOT NULL,
  note VARCHAR(255), created_by INT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_stock_product (product_id), FOREIGN KEY (product_id) REFERENCES products(id),
  FOREIGN KEY (order_id) REFERENCES orders(id), FOREIGN KEY (created_by) REFERENCES users(id));

-- DB outbox: rows are inserted PENDING in the order transaction; a worker sends + retries.
-- `body` is held only while PENDING and nulled on SENT/FAILED (log stays metadata-only).
CREATE TABLE IF NOT EXISTS email_logs (
  id INT AUTO_INCREMENT PRIMARY KEY, `to` VARCHAR(255) NOT NULL, subject VARCHAR(255) NOT NULL,
  body TEXT NULL, template VARCHAR(64) NOT NULL, provider VARCHAR(32) NOT NULL DEFAULT 'preview',
  status VARCHAR(16) NOT NULL DEFAULT 'PENDING', attempts INT NOT NULL DEFAULT 0,
  next_attempt_at DATETIME NULL, message_id VARCHAR(128), error TEXT, meta VARCHAR(500),
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_email_created (created_at), INDEX idx_email_pending (status, next_attempt_at));
