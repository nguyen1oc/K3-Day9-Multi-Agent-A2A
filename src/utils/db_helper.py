import os
import pandas as pd

class OlistDatabase:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self._load_datasets()

    def _load_datasets(self):
        """Loads and indexes the datasets for fast O(1) or O(N) queries."""
        print("Loading Olist datasets into memory...")
        
        # Load datasets
        orders_path = os.path.join(self.data_dir, "olist_orders_dataset.csv")
        items_path = os.path.join(self.data_dir, "olist_order_items_dataset.csv")
        payments_path = os.path.join(self.data_dir, "olist_order_payments_dataset.csv")
        customers_path = os.path.join(self.data_dir, "olist_customers_dataset.csv")
        sellers_path = os.path.join(self.data_dir, "olist_sellers_dataset.csv")
        reviews_path = os.path.join(self.data_dir, "olist_order_reviews_dataset.csv")
        products_path = os.path.join(self.data_dir, "olist_products_dataset.csv")
        
        # Read CSVs
        self.df_orders = pd.read_csv(orders_path)
        self.df_items = pd.read_csv(items_path)
        self.df_payments = pd.read_csv(payments_path)
        self.df_customers = pd.read_csv(customers_path)
        self.df_sellers = pd.read_csv(sellers_path)
        self.df_reviews = pd.read_csv(reviews_path)
        self.df_products = pd.read_csv(products_path)
        
        # Indexing for fast lookups
        self.df_orders.set_index("order_id", inplace=True, drop=False)
        self.df_sellers.set_index("seller_id", inplace=True, drop=False)
        self.df_products.set_index("product_id", inplace=True, drop=False)
        
        # Pre-grouping or indexing tables with duplicate order_id
        # Indexing items by order_id
        self.df_items_indexed = self.df_items.set_index("order_id", drop=False)
        # Indexing payments by order_id
        self.df_payments_indexed = self.df_payments.set_index("order_id", drop=False)
        # Indexing reviews by order_id
        self.df_reviews_indexed = self.df_reviews.set_index("order_id", drop=False)
        
        print("Datasets loaded and indexed successfully.")

    def get_order(self, order_id: str) -> dict:
        """Retrieves details of a specific order. Returns a dict or None if not found."""
        if order_id in self.df_orders.index:
            return self.df_orders.loc[order_id].to_dict()
        return None

    def get_order_items(self, order_id: str) -> list:
        """Retrieves all items belonging to a specific order. Returns list of dicts."""
        if order_id in self.df_items_indexed.index:
            sub_df = self.df_items_indexed.loc[[order_id]]
            return sub_df.to_dict(orient="records")
        return []

    def get_order_payments(self, order_id: str) -> list:
        """Retrieves all payments belonging to a specific order. Returns list of dicts."""
        if order_id in self.df_payments_indexed.index:
            sub_df = self.df_payments_indexed.loc[[order_id]]
            return sub_df.to_dict(orient="records")
        return []

    def get_order_reviews(self, order_id: str) -> list:
        """Retrieves all reviews for a specific order. Returns list of dicts."""
        if order_id in self.df_reviews_indexed.index:
            sub_df = self.df_reviews_indexed.loc[[order_id]]
            return sub_df.to_dict(orient="records")
        return []

    def get_customer(self, customer_id: str) -> dict:
        """Retrieves customer info by customer_id. Returns a dict or None."""
        # Find customer by index in customer table if indexed, or search
        # Let's index customer table on customer_id for fast lookup
        if not hasattr(self, "_customer_indexed"):
            self.df_customers.set_index("customer_id", inplace=True, drop=False)
            self._customer_indexed = True
        
        if customer_id in self.df_customers.index:
            return self.df_customers.loc[customer_id].to_dict()
        return None

    def get_seller(self, seller_id: str) -> dict:
        """Retrieves seller info by seller_id. Returns a dict or None."""
        if seller_id in self.df_sellers.index:
            return self.df_sellers.loc[seller_id].to_dict()
        return None

    def get_product(self, product_id: str) -> dict:
        """Retrieves product info by product_id. Returns a dict or None."""
        if product_id in self.df_products.index:
            return self.df_products.loc[product_id].to_dict()
        return None

if __name__ == "__main__":
    # Quick test code
    import sys
    # Assume data directory is ../../data or absolute path
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data_dir = os.path.join(base_dir, "data")
    print(f"Data directory: {data_dir}")
    
    db = OlistDatabase(data_dir)
    # Test with a dummy order if database is loaded
    print(f"Orders loaded: {len(db.df_orders)}")
