from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Float, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from pydantic import BaseModel
from typing import Optional
import os

# ==============================================================================
# APP SETUP
# ==============================================================================

app = FastAPI(title="Inventory Manager API")

# CORS — allows your frontend (running on different port) to call this API
# Without this browser blocks all API calls from frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==============================================================================
# DATABASE CONNECTION
# ==============================================================================

# Reads database URL from environment variable
# In docker-compose: postgresql://admin:password@postgres:5432/inventory
# In Kubernetes: injected via secret
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://admin:password@localhost:5432/inventory")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# ==============================================================================
# DATABASE MODEL
# This is your products table in PostgreSQL
# ==============================================================================

class Product(Base):
    __tablename__ = "products"

    id       = Column(Integer, primary_key=True, index=True)
    name     = Column(String, nullable=False)
    category = Column(String, nullable=False)
    price    = Column(Float, nullable=False)
    quantity = Column(Integer, nullable=False)

# Creates the table if it doesn't exist
Base.metadata.create_all(bind=engine)

# ==============================================================================
# PYDANTIC SCHEMAS
# These define what data the API accepts and returns
# ==============================================================================

class ProductCreate(BaseModel):
    name:     str
    category: str
    price:    float
    quantity: int

class ProductUpdate(BaseModel):
    name:     Optional[str] = None
    category: Optional[str] = None
    price:    Optional[float] = None
    quantity: Optional[int] = None

# ==============================================================================
# API ROUTES
# ==============================================================================

# Health check — Kubernetes uses this for liveness probe
@app.get("/healthz")
def health():
    return {"status": "ok"}

# Readiness check — Kubernetes uses this to know when app is ready for traffic
@app.get("/readyz")
def ready():
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return {"status": "ready"}
    except:
        raise HTTPException(status_code=503, detail="Database not ready")

# Metrics endpoint — Prometheus scrapes this
@app.get("/metrics")
def metrics():
    db = SessionLocal()
    total_products = db.query(Product).count()
    low_stock = db.query(Product).filter(Product.quantity < 10).count()
    db.close()
    return {
        "total_products": total_products,
        "low_stock_items": low_stock
    }

# Get all products
@app.get("/products")
def get_products():
    db = SessionLocal()
    products = db.query(Product).all()
    db.close()
    return products

# Get single product
@app.get("/products/{product_id}")
def get_product(product_id: int):
    db = SessionLocal()
    product = db.query(Product).filter(Product.id == product_id).first()
    db.close()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

# Create product
@app.post("/products")
def create_product(product: ProductCreate):
    db = SessionLocal()
    new_product = Product(**product.model_dump())
    db.add(new_product)
    db.commit()
    db.refresh(new_product)
    db.close()
    return new_product

# Update product
@app.put("/products/{product_id}")
def update_product(product_id: int, updates: ProductUpdate):
    db = SessionLocal()
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        db.close()
        raise HTTPException(status_code=404, detail="Product not found")
    for key, value in updates.model_dump(exclude_none=True).items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    db.close()
    return product

# Delete product
@app.delete("/products/{product_id}")
def delete_product(product_id: int):
    db = SessionLocal()
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        db.close()
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(product)
    db.commit()
    db.close()
    return {"message": "Product deleted"}