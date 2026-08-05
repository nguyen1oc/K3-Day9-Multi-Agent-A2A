import os
import csv
from typing import Dict, Any, List, Optional

class DataLoader:
    def __init__(self, data_dir: str = None):
        if data_dir is None:
            data_dir = os.path.join(os.path.dirname(__file__), "data")
        self.data_dir = data_dir
        
        self.orders: Dict[str, Dict[str, Any]] = {}
        self.items: Dict[str, List[Dict[str, Any]]] = {}
        self.payments: Dict[str, List[Dict[str, Any]]] = {}
        self.sellers: Dict[str, Dict[str, Any]] = {}
        self.products: Dict[str, Dict[str, Any]] = {}
        
        self._loaded = False

    def load_data(self):
        if self._loaded:
            return

        # Load orders
        orders_path = os.path.join(self.data_dir, "olist_orders_dataset.csv")
        if os.path.exists(orders_path):
            with open(orders_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self.orders[row["order_id"]] = row

        # Load items
        items_path = os.path.join(self.data_dir, "olist_order_items_dataset.csv")
        if os.path.exists(items_path):
            with open(items_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    oid = row["order_id"]
                    if oid not in self.items:
                        self.items[oid] = []
                    self.items[oid].append(row)

        # Load payments
        payments_path = os.path.join(self.data_dir, "olist_order_payments_dataset.csv")
        if os.path.exists(payments_path):
            with open(payments_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    oid = row["order_id"]
                    if oid not in self.payments:
                        self.payments[oid] = []
                    self.payments[oid].append(row)

        # Load sellers
        sellers_path = os.path.join(self.data_dir, "olist_sellers_dataset.csv")
        if os.path.exists(sellers_path):
            with open(sellers_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self.sellers[row["seller_id"]] = row

        # Load products
        products_path = os.path.join(self.data_dir, "olist_products_dataset.csv")
        if os.path.exists(products_path):
            with open(products_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self.products[row["product_id"]] = row

        self._loaded = True

    def get_order_details(self, order_id: str) -> Optional[Dict[str, Any]]:
        self.load_data()
        order_info = self.orders.get(order_id)
        if not order_info:
            return None

        order_items = self.items.get(order_id, [])
        order_payments = self.payments.get(order_id, [])

        # Calculate totals
        item_total = sum(float(item["price"]) for item in order_items) if order_items else 0.0
        freight_total = sum(float(item["freight_value"]) for item in order_items) if order_items else 0.0
        payment_total = sum(float(p["payment_value"]) for p in order_payments) if order_payments else 0.0

        return {
            "order_id": order_id,
            "order": order_info,
            "items": order_items,
            "payments": order_payments,
            "item_total_brl": round(item_total, 2),
            "freight_total_brl": round(freight_total, 2),
            "payment_total_brl": round(payment_total, 2)
        }

if __name__ == "__main__":
    loader = DataLoader()
    loader.load_data()
    print(f"Loaded {len(loader.orders)} orders, {len(loader.items)} order items groups, {len(loader.payments)} payment groups.")
    # Test sample lookup
    sample_order_id = "b93b079468bdf6a20fd54cf45d1e03b6" # EC_014 claimed_order_id
    res = loader.get_order_details(sample_order_id)
    print(f"Sample order lookup for {sample_order_id}:")
    print(res)
