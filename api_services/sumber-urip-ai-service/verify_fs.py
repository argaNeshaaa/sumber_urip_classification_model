"""Read-only live acceptance check. Requires approved staging credentials."""
import os
import sys
from urllib.parse import urlparse
import httpx
from app.provider import BackendAPIProvider

def main():
    fs_url=os.environ["FS_API_BASE_URL"]
    ai_url=os.environ["AI_BASE_URL"]
    for url in (fs_url, ai_url):
        u=urlparse(url)
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError("Use approved HTTPS staging URLs")
    pid=os.environ["TEST_PRODUCT_ID"]
    bid=os.environ["TEST_BRANCH_ID"]
    customer=os.environ.get("TEST_CUSTOMER_TYPE","umum")
    provider=BackendAPIProvider(fs_url,os.environ["FS_API_KEY"])
    try:
        catalog=provider.catalog()
        assert any(p["product_id"]==pid and p["is_active"] for p in catalog["products"])
        cases=[
            ("tanya_harga",f"harga {pid}",provider.price(pid),["selling_price"]),
            ("cek_stok",f"stok {pid} di {bid}",provider.stock(pid,bid,[bid]),["stock_qty","as_of_date"]),
            ("tanya_diskon",f"diskon {pid}",provider.discount(pid,customer),["default_discount_pct","maximum_discount_pct"]),
        ]
        with httpx.Client(base_url=ai_url.rstrip("/")+"/",timeout=35,follow_redirects=False) as client:
            health=client.get("health"); health.raise_for_status()
            assert health.json()["data_mode"]=="backend","AI must use backend mode"
            headers={"X-API-Key":os.environ["AI_SERVICE_KEY"]}
            for intent,message,expected,fields in cases:
                response=client.post("chat",headers=headers,json={"message":message,"branch_id":bid,"allowed_branch_ids":[bid],"customer_type":customer,"confirmed_product_id":pid})
                response.raise_for_status()
                result=response.json()
                assert result["status"]=="ready" and result["intent"]==intent and result["data_mode"]=="backend",intent
                assert result["facts"]["product_id"]==pid
                for field in fields:
                    assert result["facts"][field]==expected[field],f"{intent}: {field} mismatch"
                print(f"PASS {intent}")
            rules=provider.discount_rules()
            expected=[r for r in rules["by_customer_type"] if r["customer_type"]==customer]
            assert len(expected)==1,"Missing customer rule"
            response=client.post("chat",headers=headers,json={"message":f"aturan diskon {customer}","branch_id":bid,"allowed_branch_ids":[bid],"customer_type":customer})
            response.raise_for_status()
            result=response.json()
            assert result["status"]=="ready" and result["intent"]=="tanya_diskon" and result["data_mode"]=="backend"
            assert result["facts"]["query_type"]=="discount_rules"
            assert result["facts"]["by_customer_type"]==expected
            assert result["sources"]==["backend_discount_rules_api"]
            print("PASS discount rules")
            body={"message":f"stok {pid}","branch_id":bid,"allowed_branch_ids":[bid]}
            assert client.post("chat",json=body).status_code==401
            other=next(b for b in ("BR01","BR02","BR03") if b!=bid)
            assert client.post("chat",headers=headers,json={**body,"branch_id":other}).status_code==403
            print("PASS authentication and scope")
    finally:
        provider.close()

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)
