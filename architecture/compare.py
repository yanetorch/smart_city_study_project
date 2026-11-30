"""Run from the archive root with both demo stacks started. Requires Python 3.11 and httpx."""
import asyncio
import csv
import json
import re
import statistics
import subprocess
import time
import uuid
from pathlib import Path
import httpx

BODY = dict(title="Нет освещения", description="Во дворе погас фонарь", category="electricity", address="ул. Ленина, 12")
CREDENTIALS = dict(username="study_" + uuid.uuid4().hex[:10], password="study-pass-2026", email="resident@example.test")

class Stand:
    def __init__(self, mono):
        self.mono = mono
        self.name = "monolith" if mono else "microservices"
        self.url = "http://127.0.0.1:" + ("8190" if mono else "8191")
        self.cmd = ["architecture/stand", "mono" if mono else "micro"]
        self.table = "notification.notifications" if mono else "notifications"

    def sql(self, stmt):
        return self.compose("exec","-T","monolith_db" if self.mono else "notification_db",
            "psql","-v","ON_ERROR_STOP=1","-U","admin","-d","city" if self.mono else "notification","-Atc",stmt)

    def compose(self, *args):
        return subprocess.check_output(self.cmd + list(args), text=True).strip()

    def login(self):
        r = httpx.post(self.url + "/api/auth/register", json=CREDENTIALS)
        r.raise_for_status()
        self.user_id = int(r.json()["id"])
        r = httpx.post(self.url + "/api/auth/login", json=CREDENTIALS)
        r.raise_for_status()
        self.headers = {"Authorization": "Bearer " + r.json()["access_token"]}

    def count(self):
        return int(self.sql(f"SELECT count(*) FROM {self.table} WHERE user_id={self.user_id}"))

    def wait(self, target):
        for _ in range(60):
            if self.count() == target:
                return
            time.sleep(.5)
        raise RuntimeError((self.name, target))

    def memory(self):
        ids = self.compose("ps","-q").splitlines()
        rows = subprocess.check_output(["docker","stats","--no-stream","--format","{{.MemUsage}}",*ids],text=True)
        total = 0
        for row in rows.splitlines():
            value,unit = re.fullmatch(r"([.\d]+)(\w+)",row.split("/")[0].strip()).groups()
            total += float(value)*{"B":1/2**20,"KiB":1/1024,"MiB":1,"GiB":1024}[unit]
        return total

    async def batch(self, size):
        queue = iter(range(size))
        delays = []
        async with httpx.AsyncClient(base_url=self.url, headers=self.headers, timeout=60) as client:
            async def worker():
                for _ in queue:
                    start = time.perf_counter()
                    r = await client.post("/api/utility/issues",json=BODY)
                    elapsed = time.perf_counter()-start
                    assert r.status_code == 201 and r.json()["status"] == "new", r.text
                    delays.append(1000*elapsed)
            start = time.perf_counter()
            await asyncio.gather(*(worker() for _ in range(10)))
            seconds = time.perf_counter()-start
        return statistics.mean(delays), size/seconds, sorted(delays)[int(.95*size)-1]

    def failure(self):
        before = self.count()
        marker = "fault_" + uuid.uuid4().hex
        constraint = "check_" + marker
        self.sql(f"ALTER TABLE {self.table} ADD CONSTRAINT {constraint} CHECK (message NOT LIKE '%{marker}%')")
        try:
            r = httpx.post(self.url+"/api/utility/issues",headers=self.headers,json={**BODY,"title":marker})
            assert r.status_code == 201, r.text
            issue = r.json()
            assert httpx.get(self.url+f"/api/utility/issues/{issue['id']}",headers=self.headers).json()["status"] == "new"
            service = "monolith" if self.mono else "notification_service"
            for _ in range(30):
                if constraint in self.compose("logs","--tail","200",service):
                    break
                time.sleep(.2)
            else:
                raise RuntimeError("Missing fault in application logs")
            assert self.count() == before
            return dict(http=201,id=issue["id"],read=200,status="new",inbox_delta=0,error="CheckViolation")
        finally:
            self.sql(f"ALTER TABLE {self.table} DROP CONSTRAINT {constraint}")

if __name__ == "__main__":
    stands = [Stand(False),Stand(True)]
    for s in stands:
        s.login()
        old=s.count()
        asyncio.run(s.batch(10))
        s.wait(old+10)
    with open("architecture/measurements.csv","w",newline="") as f:
        out=csv.writer(f, lineterminator="\n")
        out.writerow(["architecture","run","requests","mean_ms","rps","p95_ms","stack_MiB"])
        for run in range(1,4):
            for s in (stands if run%2 else stands[::-1]):
                old=s.count()
                latency,rps,p95=asyncio.run(s.batch(200))
                s.wait(old+200)
                row=[s.name,run,200,*[round(x,2) for x in (latency,rps,p95,s.memory())]]
                print(row,flush=True)
                out.writerow(row); f.flush()
    Path("architecture/failure.json").write_text(json.dumps({s.name:s.failure() for s in stands},indent=2))
