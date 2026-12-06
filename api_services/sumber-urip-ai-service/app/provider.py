"""Proposed FS contract, not a verified integration. No CSV fallback."""
import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
from datetime import date

class Facts(BaseModel):
    model_config = ConfigDict(strict=True, extra='ignore', allow_inf_nan=False)
    product_id: str
class Price(Facts):
    selling_price: int = Field(ge=0)
    currency: Literal['IDR']
class Stock(Facts):
    branch_id: str
    stock_qty: int = Field(ge=0)
    as_of_date: str
class Discount(Facts):
    customer_type: str
    default_discount_pct: float = Field(ge=0, le=100)
    maximum_discount_pct: float = Field(ge=0, le=100)
    @model_validator(mode='after')
    def ordered(self):
        if self.default_discount_pct > self.maximum_discount_pct: raise ValueError('invalid discount')
        return self
class BackendAPIProvider:
    mode='backend'
    def __init__(self, base_url, key, transport=None):
        self.client=httpx.Client(base_url=base_url.rstrip('/')+'/', headers={'X-API-Key':key}, timeout=5, follow_redirects=False, transport=transport)
    def close(self): self.client.close()
    def _get(self, route, schema, **params):
        r=self.client.get(route,params=params); r.raise_for_status()
        obj=schema.model_validate(r.json())
        if any(getattr(obj,k)!=v for k,v in params.items()): raise ValueError('backend identity mismatch')
        return obj.model_dump()
    def price(self,pid):
        f=self._get('price',Price,product_id=pid); f.pop('product_id')
        return {**f,'source':'backend_price_api'}
    def stock(self,pid,bid):
        f=self._get('stock',Stock,product_id=pid,branch_id=bid); date.fromisoformat(f['as_of_date']); f.pop('product_id'); f.pop('branch_id')
        return {**f,'status':'available_data','source':'backend_stock_api'}
    def discount(self,pid,customer):
        f=self._get('discount',Discount,product_id=pid,customer_type=customer); f.pop('product_id'); f.pop('customer_type')
        return {**f,'source':'backend_discount_api'}
