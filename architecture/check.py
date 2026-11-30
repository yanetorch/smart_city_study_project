"""Smoke test through the same HTTP gateway used by Vue. Run on a demo stack."""
import sys
import time
import uuid
import httpx

def check(base):
    with httpx.Client(base_url=base, timeout=30) as c:
        def request(method, path, status, **kwargs):
            r = c.request(method, path, **kwargs)
            assert r.status_code == status, (path, r.status_code, r.text)
            return r.json() if r.content else None

        assert 'id="app"' in c.get('/').text
        name = "demo_" + uuid.uuid4().hex[:12]
        user = dict(username=name, email=name+"@example.test", password="demo-password")
        uid = request("POST", "/api/auth/register", 201, json=user)["id"]
        token = request("POST", "/api/auth/login", 200, json=user)["access_token"]
        c.headers["Authorization"] = "Bearer " + token
        issue = request("POST", "/api/utility/issues", 201, json=dict(title="Нет воды", description="Проверка", address="Ленина, 1", category="water"))
        issue = request("PUT", f"/api/utility/issues/{issue['id']}", 200, json=dict(status="resolved"))
        assert len(issue["history"]) == 2

        parking = request("GET", "/api/transport/parking", 200)[0]
        res = request("POST", f"/api/transport/parking/{parking['id']}/reserve", 201, json=dict(car_number="DEMO123",hours=1))
        bills = request("GET", f"/api/billing/accounts/{uid}/invoices", 200)
        bill = next(x for x in bills if x["id"] == res["invoice_id"])
        request("POST","/api/billing/payments",201,json=dict(invoice_id=bill["id"],amount=bill["amount"]))
        request("POST",f"/api/transport/reservations/{res['id']}/cancel",200)
        for _ in range(50):
            inbox = request("GET", "/api/notification/notifications", 200)
            if len(inbox) >= 5:
                break
            time.sleep(.2)
        assert len(inbox) == 5, inbox
        assert all(msg["user_id"] == uid for msg in inbox)
        request("POST",f"/api/notification/notifications/{inbox[0]['id']}/read",204)
        assert request("GET", "/api/notification/notifications", 200)[0]["is_read"]
        print("OK:",base,"ЖКХ, бронь, счёт, оплата, отмена, пять уведомлений и отметка прочтения")

if __name__ == "__main__":
    check(sys.argv[1] if len(sys.argv)>1 else "http://localhost:8190")
