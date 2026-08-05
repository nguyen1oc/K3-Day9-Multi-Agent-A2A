from typing import Any

import pandas as pd

from config import DATA_DIR


class DataLoader:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_datasets()
        return cls._instance

    def _load_datasets(self):
        """Loads all Olist CSV files into indexed DataFrames for fast retrieval."""
        orders_path = DATA_DIR / "olist_orders_dataset.csv"
        items_path = DATA_DIR / "olist_order_items_dataset.csv"
        payments_path = DATA_DIR / "olist_order_payments_dataset.csv"
        sellers_path = DATA_DIR / "olist_sellers_dataset.csv"
        products_path = DATA_DIR / "olist_products_dataset.csv"
        customers_path = DATA_DIR / "olist_customers_dataset.csv"

        self.orders_df = (
            pd.read_csv(orders_path) if orders_path.exists() else pd.DataFrame()
        )
        self.items_df = (
            pd.read_csv(items_path) if items_path.exists() else pd.DataFrame()
        )
        self.payments_df = (
            pd.read_csv(payments_path) if payments_path.exists() else pd.DataFrame()
        )
        self.sellers_df = (
            pd.read_csv(sellers_path) if sellers_path.exists() else pd.DataFrame()
        )
        self.products_df = (
            pd.read_csv(products_path) if products_path.exists() else pd.DataFrame()
        )
        self.customers_df = (
            pd.read_csv(customers_path) if customers_path.exists() else pd.DataFrame()
        )

    def get_order_context(self, order_id: str) -> dict[str, Any]:
        """
        Extracts all relevant tabular details for a given order_id.
        Returns a structured dictionary with order, items, payments, and aggregated totals.
        """
        # Order details
        order_rows = self.orders_df[self.orders_df["order_id"] == order_id]
        if order_rows.empty:
            order_info = {
                "order_id": order_id,
                "order_status": "unknown",
                "order_delivered_carrier_date": None,
                "order_delivered_customer_date": None,
                "order_estimated_delivery_date": None,
            }
        else:
            row = order_rows.iloc[0]
            order_info = {
                "order_id": order_id,
                "order_status": str(row["order_status"])
                if pd.notna(row["order_status"])
                else "",
                "order_delivered_carrier_date": str(row["order_delivered_carrier_date"])
                if pd.notna(row["order_delivered_carrier_date"])
                else "",
                "order_delivered_customer_date": str(
                    row["order_delivered_customer_date"]
                )
                if pd.notna(row["order_delivered_customer_date"])
                else "",
                "order_estimated_delivery_date": str(
                    row["order_estimated_delivery_date"]
                )
                if pd.notna(row["order_estimated_delivery_date"])
                else "",
            }

        # Item details
        item_rows = self.items_df[self.items_df["order_id"] == order_id]
        items_list = []
        item_total = 0.0
        freight_total = 0.0

        for _, item in item_rows.iterrows():
            price = round(float(item["price"]), 2)
            freight = round(float(item["freight_value"]), 2)
            item_total += price
            freight_total += freight
            items_list.append(
                {
                    "order_item_id": int(item["order_item_id"]),
                    "product_id": str(item["product_id"]),
                    "seller_id": str(item["seller_id"]),
                    "shipping_limit_date": str(item["shipping_limit_date"])
                    if pd.notna(item["shipping_limit_date"])
                    else "",
                    "price": price,
                    "freight_value": freight,
                }
            )

        item_total_brl = round(item_total, 2)
        freight_total_brl = round(freight_total, 2)

        # Payment details
        payment_rows = self.payments_df[self.payments_df["order_id"] == order_id]
        payments_list = []
        payment_total = 0.0

        for _, pymt in payment_rows.iterrows():
            val = round(float(pymt["payment_value"]), 2)
            payment_total += val
            payments_list.append(
                {
                    "payment_sequential": int(pymt["payment_sequential"]),
                    "payment_type": str(pymt["payment_type"]),
                    "payment_installments": int(pymt["payment_installments"]),
                    "payment_value": val,
                }
            )

        payment_total_brl = round(payment_total, 2)

        return {
            "order": order_info,
            "items": items_list,
            "payments": payments_list,
            "financials": {
                "item_total_brl": item_total_brl,
                "freight_total_brl": freight_total_brl,
                "payment_total_brl": payment_total_brl,
            },
        }
