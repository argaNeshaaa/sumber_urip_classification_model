"""Read-only FS adapter. No fallback to simulated facts."""
import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
from datetime import date

class Strict(BaseModel):
    model_config=ConfigDict(strict=True, extra='ignore', allow_inf_nan=False)

class Facts(Strict):
    product_id: str = Field(min_length=1,max_length=10)
    product_name: str = Field(min_length=1)

class Price(Facts):
    category_name: str
    selling_price: int = Field(ge=0)
    currency: Literal['IDR']
    is_active: bool

class Stock(Facts):
    branch_id: str
    branch_name: str = Field(min_length=1)
    is_service: bool
    stock_qty: int | None = Field(ge=0)
    minimum_stock: int | None = Field(ge=0)
    as_of_date: str
    @model_validator(mode='after')
    def valid_stock(self):
        if self.is_service:
            if self.stock_qty is not None or self.minimum_stock is not None:
                raise ValueError('service stock must be null')
        elif self.stock_qty is None or self.minimum_stock is None:
            raise ValueError('physical stock must be present')
        if date.fromisoformat(self.as_of_date).isoformat()!=self.as_of_date:
            raise ValueError('invalid snapshot date')
        return self

class Discount(Facts):
    customer_type: Literal['umum','rekanan','keluarga','pemerintah']
    mode: str = Field(min_length=1)
    default_discount_pct: float = Field(ge=0,le=100)
    maximum_discount_pct: float = Field(ge=0,le=100)
    selling_price: int = Field(ge=0)
    estimated_price_after_default_discount: int = Field(ge=0)
    estimated_price_after_max_discount: int = Field(ge=0)
    currency: Literal['IDR']
    @model_validator(mode='after')
    def ordered(self):
        if self.default_discount_pct>self.maximum_discount_pct:
            raise ValueError('invalid discount')
        if self.mode=='inactive' and (self.default_discount_pct or self.maximum_discount_pct):
            raise ValueError('inactive discount must be zero')
        if not self.estimated_price_after_max_discount<=self.estimated_price_after_default_discount<=self.selling_price:
            raise ValueError('invalid discount estimates')
        return self

class CustomerDiscountRule(Strict):
    customer_type: Literal['umum','rekanan','keluarga','pemerintah']
    mode: str = Field(min_length=1,max_length=40)
    default_pct_of_limit: float = Field(ge=0,le=100)
    max_pct_of_limit: float = Field(ge=0,le=100)
    rule_status: str = Field(min_length=1,max_length=40)
    # Free-text note is intentionally not exposed to the chatbot.
    @model_validator(mode='after')
    def ordered(self):
        if self.default_pct_of_limit>self.max_pct_of_limit:
            raise ValueError('invalid rule range')
        return self

class CategoryDiscountLimit(Strict):
    category: str = Field(min_length=1,max_length=120)
    batas_standar_min_pct: float = Field(ge=0,le=100)
    batas_standar_maks_pct: float = Field(ge=0,le=100)
    @model_validator(mode='after')
    def ordered(self):
        if self.batas_standar_min_pct>self.batas_standar_maks_pct:
            raise ValueError('invalid category limit')
        return self

class DiscountRules(Strict):
    by_customer_type: list[CustomerDiscountRule] = Field(max_length=4)
    limit_by_category: list[CategoryDiscountLimit] = Field(max_length=100)
    @model_validator(mode='after')
    def unique_keys(self):
        if len({r.customer_type for r in self.by_customer_type})!=len(self.by_customer_type):
            raise ValueError('duplicate customer rules')
        if len({r.category.strip().casefold() for r in self.limit_by_category})!=len(self.limit_by_category):
            raise ValueError('duplicate category limits')
        return self

class CatalogProduct(Facts):
    category_name: str
    subcategory: str | None = None
    brand: str | None = None
    size_spec: str | None = None
    is_active: bool

class CatalogResponse(Strict):
    products: list[CatalogProduct]
    total: int = Field(ge=0)
    last_updated: str | None = None
    @model_validator(mode='after')
    def unique_ids(self):
        if len({p.product_id for p in self.products})!=len(self.products):
            raise ValueError('duplicate product IDs')
        return self

class BackendAPIProvider:
    mode='backend'
    def __init__(self,base_url,key,transport=None):
        self.client=httpx.Client(base_url=base_url.rstrip('/')+'/',headers={'X-API-Key':key},timeout=5,follow_redirects=False,transport=transport)
    def close(self): self.client.close()
    def _get(self,route,schema,headers=None,**params):
        r=self.client.get(route,params=params,headers=headers)
        r.raise_for_status()
        obj=schema.model_validate(r.json())
        if any(getattr(obj,k)!=v for k,v in params.items()):
            raise ValueError('backend identity mismatch')
        return obj.model_dump()
    def price(self,pid):
        f=self._get('price',Price,product_id=pid)
        f.pop('product_id')
        return {**f,'status':'available_data' if f['is_active'] else 'unavailable','source':'backend_price_api'}
    def stock(self,pid,bid,allowed_branch_ids=None):
        allowed=set(allowed_branch_ids or [])
        if bid not in allowed or not allowed<={'BR01','BR02','BR03'}:
            raise ValueError('branch access denied')
        f=self._get('stock',Stock,headers={'X-Allowed-Branches':','.join(sorted(allowed))},product_id=pid,branch_id=bid)
        f.pop('product_id'); f.pop('branch_id')
        return {**f,'status':'not_applicable' if f['is_service'] else 'available_data','source':'backend_stock_api'}
    def discount(self,pid,customer):
        f=self._get('discount',Discount,product_id=pid,customer_type=customer)
        f.pop('product_id'); f.pop('customer_type')
        return {**f,'source':'backend_discount_api'}
    def discount_rules(self):
        f=self._get('discount-rules',DiscountRules)
        return {**f,'source':'backend_discount_rules_api'}
    def catalog(self,updated_since=None):
        params={'updated_since':updated_since} if updated_since is not None else {}
        r=self.client.get('catalog',params=params)
        r.raise_for_status()
        result=CatalogResponse.model_validate(r.json())
        if updated_since is None and result.total!=len(result.products):
            raise ValueError('incomplete catalog snapshot')
        return result.model_dump()
