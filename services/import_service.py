"""US-010: Import item list from CSV/JSON"""
import csv
import json
from services import db

def validate_product_row(row):
    """Validate a single product row from import file"""
    errors = []

    # Required fields
    required = ['sku', 'name', 'price']
    for field in required:
        if field not in row or not row[field]:
            errors.append(f"Missing required field: {field}")

    # Validate price
    try:
        price = float(row.get('price', 0))
        if price < 0:
            errors.append("Price cannot be negative")
    except ValueError:
        errors.append("Invalid price format")

    # Validate GST rate
    if 'gst_rate' in row and row['gst_rate']:
        try:
            gst = float(row['gst_rate'])
            if gst < 0 or gst > 100:
                errors.append("GST rate must be between 0 and 100")
        except ValueError:
            errors.append("Invalid GST rate format")

    # Validate stock
    if 'stock' in row and row['stock']:
        try:
            stock = int(row['stock'])
            if stock < 0:
                errors.append("Stock cannot be negative")
        except ValueError:
            errors.append("Invalid stock format")

    return errors

def import_from_csv(file_content):
    """Import products from CSV file"""
    results = {
        'success': [],
        'errors': [],
        'total': 0
    }

    try:
        # Parse CSV
        csv_data = csv.DictReader(file_content.decode('utf-8').splitlines())

        for idx, row in enumerate(csv_data, start=1):
            results['total'] += 1

            # Validate row
            validation_errors = validate_product_row(row)
            if validation_errors:
                results['errors'].append({
                    'row': idx,
                    'data': row,
                    'errors': validation_errors
                })
                continue

            # Insert product
            try:
                query = """
                    INSERT INTO products (sku, name, price, gst_rate, stock,
                    low_stock_threshold)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    name = VALUES(name),
                    price = VALUES(price),
                    gst_rate = VALUES(gst_rate),
                    stock = stock + VALUES(stock)
                """
                params = (
                    row['sku'],
                    row['name'],
                    float(row['price']),
                    float(row.get('gst_rate', 18.0)),
                    int(row.get('stock', 0)),
                    int(row.get('low_stock_threshold', 10))
                )
                db.execute(query, params)
                results['success'].append({
                    'row': idx,
                    'sku': row['sku'],
                    'name': row['name']
                })

                # Log audit
                db.execute(
                    "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
                    ('PRODUCT_IMPORTED', 'system', json.dumps({'sku': row['sku']}))
                )

            except Exception as error:  # pylint: disable=broad-exception-caught
                results['errors'].append({
                    'row': idx,
                    'data': row,
                    'errors': [str(error)]
                })

    except Exception as error:  # pylint: disable=broad-exception-caught
        results['errors'].append({
            'row': 0,
            'data': {},
            'errors': [f"File parsing error: {str(error)}"]
        })

    return results

def import_from_json(file_content):
    """Import products from JSON file"""
    results = {
        'success': [],
        'errors': [],
        'total': 0
    }

    try:
        # Parse JSON
        data = json.loads(file_content.decode('utf-8'))

        # Support both array and object with 'products' key
        products = data if isinstance(data, list) else data.get('products', [])

        for idx, row in enumerate(products, start=1):
            results['total'] += 1

            # Validate row
            validation_errors = validate_product_row(row)
            if validation_errors:
                results['errors'].append({
                    'row': idx,
                    'data': row,
                    'errors': validation_errors
                })
                continue

            # Insert product
            try:
                query = """
                    INSERT INTO products (sku, name, price, gst_rate, stock,
                    low_stock_threshold)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    name = VALUES(name),
                    price = VALUES(price),
                    gst_rate = VALUES(gst_rate),
                    stock = stock + VALUES(stock)
                """
                params = (
                    row['sku'],
                    row['name'],
                    float(row['price']),
                    float(row.get('gst_rate', 18.0)),
                    int(row.get('stock', 0)),
                    int(row.get('low_stock_threshold', 10))
                )
                db.execute(query, params)
                results['success'].append({
                    'row': idx,
                    'sku': row['sku'],
                    'name': row['name']
                })

                # Log audit
                db.execute(
                    "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
                    ('PRODUCT_IMPORTED', 'system', json.dumps({'sku': row['sku']}))
                )

            except Exception as error:  # pylint: disable=broad-exception-caught
                results['errors'].append({
                    'row': idx,
                    'data': row,
                    'errors': [str(error)]
                })

    except json.JSONDecodeError as error:
        results['errors'].append({
            'row': 0,
            'data': {},
            'errors': [f"Invalid JSON format: {str(error)}"]
        })
    except Exception as error:  # pylint: disable=broad-exception-caught
        results['errors'].append({
            'row': 0,
            'data': {},
            'errors': [f"File processing error: {str(error)}"]
        })

    return results


def get_import_template_csv():
    """Generate CSV template for product import"""
    return ("sku,name,price,gst_rate,stock,low_stock_threshold\n"
            "SKU001,Sample Product,99.99,18.0,100,10")

def get_import_template_json():
    """Generate JSON template for product import"""
    template = {
        "products": [
            {
                "sku": "SKU001",
                "name": "Sample Product",
                "price": 99.99,
                "gst_rate": 18.0,
                "stock": 100,
                "low_stock_threshold": 10
            }
        ]
    }
    return json.dumps(template, indent=2)
