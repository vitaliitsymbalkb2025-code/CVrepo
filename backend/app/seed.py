"""Idempotent seed with fictional data. Run: python -m app.seed

Invented names only: no real brands, no real people, no personal data.
"""
from decimal import Decimal as D

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import (
    BatchStatus,
    Customer,
    CustomerType,
    Order,
    OrderItem,
    OrderStatus,
    Product,
    ProductionBatch,
    RawMaterial,
    RecipeItem,
    StockMovement,
    Supplier,
)

SUPPLIERS = ["SweetSource Ltd", "ColorChem Trading", "GelPro Supply"]

# name, unit, stock, min_stock, price, supplier
RAW = [
    ("Sugar (fine)", "kg", 800, 300, 28, "SweetSource Ltd"),
    ("Glucose syrup", "kg", 150, 100, 45, "SweetSource Ltd"),
    ("Potato starch", "kg", 120, 60, 38, "SweetSource Ltd"),
    ("Gelatin", "kg", 18, 20, 310, "GelPro Supply"),
    ("Glycerin", "kg", 40, 25, 95, "GelPro Supply"),
    ("Citric acid", "kg", 12, 5, 70, "GelPro Supply"),
    ("Dye base red", "kg", 6, 4, 520, "ColorChem Trading"),
    ("Dye base blue", "kg", 3, 4, 540, "ColorChem Trading"),
    ("Dye base yellow", "kg", 5, 4, 500, "ColorChem Trading"),
    ("Packaging jar 100 ml", "pcs", 900, 500, 6, "SweetSource Ltd"),
    ("Packaging pack 1 kg", "pcs", 250, 200, 9, "SweetSource Ltd"),
]

# sku, line, name, unit, price, stock
PRODUCTS = [
    ("MST-WHT-1K", "Mastic", "Sugar mastic white 1 kg", "pcs", 285, 40),
    ("MST-RED-1K", "Mastic", "Sugar mastic red 1 kg", "pcs", 310, 15),
    ("GEL-RED-100", "Gel dyes", "Gel dye red 100 ml", "pcs", 140, 60),
    ("GEL-BLU-100", "Gel dyes", "Gel dye blue 100 ml", "pcs", 140, 8),
    ("DRY-YEL-50", "Dry dyes", "Dry dye yellow 50 g", "pcs", 95, 70),
    ("PWD-SUG-1K", "Powdered sugar", "Powdered sugar 1 kg", "pcs", 75, 120),
    ("NEW-PST-500", "Aurora (new line)", "Aurora pastel mastic 500 g", "pcs", 195, 0),
]

# product sku -> [(raw name, qty per 1 unit)]
RECIPES = {
    "MST-WHT-1K": [("Sugar (fine)", "0.700"), ("Glucose syrup", "0.150"), ("Gelatin", "0.020"),
                   ("Glycerin", "0.030"), ("Packaging pack 1 kg", "1")],
    "MST-RED-1K": [("Sugar (fine)", "0.690"), ("Glucose syrup", "0.150"), ("Gelatin", "0.020"),
                   ("Glycerin", "0.030"), ("Dye base red", "0.010"), ("Packaging pack 1 kg", "1")],
    "GEL-RED-100": [("Glucose syrup", "0.050"), ("Glycerin", "0.020"), ("Dye base red", "0.025"),
                    ("Citric acid", "0.001"), ("Packaging jar 100 ml", "1")],
    "GEL-BLU-100": [("Glucose syrup", "0.050"), ("Glycerin", "0.020"), ("Dye base blue", "0.025"),
                    ("Citric acid", "0.001"), ("Packaging jar 100 ml", "1")],
    "DRY-YEL-50": [("Potato starch", "0.030"), ("Dye base yellow", "0.020"), ("Packaging jar 100 ml", "1")],
    "PWD-SUG-1K": [("Sugar (fine)", "0.980"), ("Potato starch", "0.020"), ("Packaging pack 1 kg", "1")],
    "NEW-PST-500": [("Sugar (fine)", "0.340"), ("Glucose syrup", "0.075"), ("Gelatin", "0.010"),
                    ("Glycerin", "0.015"), ("Dye base blue", "0.002"), ("Packaging pack 1 kg", "1")],
}

CUSTOMERS = [
    ("Cake Studio Olena (demo)", CustomerType.confectioner, "olena@example.com", "Lviv"),
    ("Bakery Golden Crust (demo)", CustomerType.bakery, "crust@example.com", "Kyiv"),
    ("Sweet Corner shop (demo)", CustomerType.shop, "corner@example.com", "Lviv"),
    ("Website customer #1 (demo)", CustomerType.website, "web1@example.com", "Odesa"),
    ("Marketplace buyer #1 (demo)", CustomerType.marketplace, None, "Kharkiv"),
]

# customer name, status, source, [(sku, qty)]
ORDERS = [
    ("Cake Studio Olena (demo)", OrderStatus.confirmed, "manual", [("MST-WHT-1K", 10), ("GEL-RED-100", 12)]),
    ("Bakery Golden Crust (demo)", OrderStatus.new, "manual", [("PWD-SUG-1K", 50), ("MST-RED-1K", 8)]),
    ("Sweet Corner shop (demo)", OrderStatus.in_production, "manual", [("GEL-BLU-100", 30)]),
    ("Website customer #1 (demo)", OrderStatus.delivered, "website", [("DRY-YEL-50", 3)]),
    ("Marketplace buyer #1 (demo)", OrderStatus.shipped, "marketplace", [("MST-WHT-1K", 2)]),
]


def seed(session: Session) -> None:
    if session.scalar(select(Supplier.id).limit(1)) is not None:
        print("Database already seeded, nothing to do.")
        return

    suppliers = {n: Supplier(name=n) for n in SUPPLIERS}
    session.add_all(suppliers.values())

    raw = {}
    for name, unit, stock, min_stock, price, sup in RAW:
        raw[name] = RawMaterial(name=name, unit=unit, stock_qty=D(stock), min_stock=D(min_stock),
                                unit_price=D(price), supplier=suppliers[sup])
    session.add_all(raw.values())

    products = {}
    for sku, line, name, unit, price, stock in PRODUCTS:
        products[sku] = Product(sku=sku, line=line, name=name, unit=unit, price=D(price), stock_qty=D(stock))
    session.add_all(products.values())

    for sku, items in RECIPES.items():
        for raw_name, qty in items:
            products[sku].recipe.append(RecipeItem(raw_material=raw[raw_name], qty_per_unit=D(qty)))

    customers = {}
    for name, ctype, email, city in CUSTOMERS:
        customers[name] = Customer(name=name, type=ctype, email=email, city=city)
    session.add_all(customers.values())

    for cust, status, source, items in ORDERS:
        order = Order(customer=customers[cust], status=status, source=source)
        for sku, qty in items:
            order.items.append(OrderItem(product=products[sku], qty=D(qty), unit_price=products[sku].price))
        session.add(order)

    # a few batches so the production page is not empty (statuses only; stock is untouched until a batch is done)
    for sku, qty, status in [("MST-WHT-1K", "30", BatchStatus.planned), ("GEL-BLU-100", "50", BatchStatus.planned), ("MST-RED-1K", "20", BatchStatus.in_progress)]:
        session.add(ProductionBatch(product=products[sku], qty=D(qty), status=status))

    # opening balances in the stock journal, so journal and stock agree from day one
    session.flush()  # assigns primary keys
    for rm in raw.values():
        session.add(StockMovement(raw_material_id=rm.id, delta=rm.stock_qty, reason="opening_balance", ref="seed"))
    for p in products.values():
        if p.stock_qty > 0:
            session.add(StockMovement(product_id=p.id, delta=p.stock_qty, reason="opening_balance", ref="seed"))
    session.commit()
    print("Seed complete.")


# Extra products of the new "Aurora" line sold on the concept site: sku, name, price, stock, recipe [(raw, qty)]
AURORA = [
    ("AUR-MST-ROSE-500", "Aurora pastel mastic rose 500 g", 195, 25,
     [("Sugar (fine)", "0.340"), ("Glucose syrup", "0.075"), ("Gelatin", "0.010"), ("Glycerin", "0.015"),
      ("Dye base red", "0.002"), ("Packaging pack 1 kg", "1")]),
    ("AUR-MST-MINT-500", "Aurora pastel mastic mint 500 g", 195, 12,
     [("Sugar (fine)", "0.340"), ("Glucose syrup", "0.075"), ("Gelatin", "0.010"), ("Glycerin", "0.015"),
      ("Dye base yellow", "0.001"), ("Dye base blue", "0.001"), ("Packaging pack 1 kg", "1")]),
    ("AUR-GEL-PEARL-100", "Aurora pearl gel dye 100 ml", 165, 0,
     [("Glucose syrup", "0.050"), ("Glycerin", "0.020"), ("Dye base blue", "0.010"), ("Citric acid", "0.001"),
      ("Packaging jar 100 ml", "1")]),
    ("AUR-DRY-GLOW-50", "Aurora glow dry dye 50 g", 120, 30,
     [("Potato starch", "0.030"), ("Dye base yellow", "0.010"), ("Packaging jar 100 ml", "1")]),
    ("AUR-MST-PEACH-500", "Aurora pastel mastic peach 500 g", 195, 18,
     [("Sugar (fine)", "0.340"), ("Glucose syrup", "0.075"), ("Gelatin", "0.010"), ("Glycerin", "0.015"),
      ("Dye base red", "0.001"), ("Dye base yellow", "0.001"), ("Packaging pack 1 kg", "1")]),
    ("AUR-MST-WHT-1K", "Aurora white mastic 1 kg", 295, 35,
     [("Sugar (fine)", "0.700"), ("Glucose syrup", "0.150"), ("Gelatin", "0.020"), ("Glycerin", "0.030"),
      ("Packaging pack 1 kg", "1")]),
    ("AUR-GEL-ROSE-100", "Aurora rose gel dye 100 ml", 165, 22,
     [("Glucose syrup", "0.050"), ("Glycerin", "0.020"), ("Dye base red", "0.015"), ("Citric acid", "0.001"),
      ("Packaging jar 100 ml", "1")]),
    ("AUR-GEL-SKY-100", "Aurora sky gel dye 100 ml", 165, 0,
     [("Glucose syrup", "0.050"), ("Glycerin", "0.020"), ("Dye base blue", "0.012"), ("Citric acid", "0.001"),
      ("Packaging jar 100 ml", "1")]),
    ("AUR-DRY-ROSE-50", "Aurora rose dry dye 50 g", 120, 14,
     [("Potato starch", "0.030"), ("Dye base red", "0.010"), ("Packaging jar 100 ml", "1")]),
    ("AUR-PWD-VAN-500", "Aurora powdered sugar 500 g", 55, 80,
     [("Sugar (fine)", "0.490"), ("Potato starch", "0.010"), ("Packaging pack 1 kg", "1")]),
    ("AUR-PWD-FINE-1K", "Aurora powdered sugar 1 kg", 95, 60,
     [("Sugar (fine)", "0.980"), ("Potato starch", "0.020"), ("Packaging pack 1 kg", "1")]),
]


def seed_aurora(session: Session) -> None:
    """Idempotent: adds the Aurora products that are missing (safe to run on an already seeded database)."""
    for sku, name, price, stock, recipe in AURORA:
        if session.scalar(select(Product.id).where(Product.sku == sku)):
            continue
        product = Product(sku=sku, line="Aurora (new line)", name=name, unit="pcs", price=D(price), stock_qty=D(stock))
        for raw_name, qty in recipe:
            rm = session.scalar(select(RawMaterial).where(RawMaterial.name == raw_name))
            if rm is not None:
                product.recipe.append(RecipeItem(raw_material=rm, qty_per_unit=D(qty)))
        session.add(product)
        session.flush()
        if product.stock_qty > 0:
            session.add(StockMovement(product_id=product.id, delta=product.stock_qty, reason="opening_balance", ref="seed"))
    session.commit()


if __name__ == "__main__":
    with SessionLocal() as s:
        seed(s)
        seed_aurora(s)
