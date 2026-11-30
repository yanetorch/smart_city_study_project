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
        self.url = "http://127.0.0.1:" + ("8090" if mono else "8091")
        self.mail = "http://127.0.0.1:" + ("8026" if mono else "8027")
        self.cmd = ["docker", "compose", "-p", "citymono" if mono else "citymicro", "-f", "docker-compose.yaml"]
        if mono:
            self.cmd += ["-f", "mono.yaml"]
        self.cmd += ["-f", "demo.yaml" if mono else "micro-demo.yaml"]

    def compose(self, *args):
        return subprocess.check_output(self.cmd + list(args), text=True).strip()

    def login(self):
        r = httpx.post(self.url + "/api/auth/register", json=CREDENTIALS)
        r.raise_for_status()
        r = httpx.post(self.url + "/api/auth/login", json=CREDENTIALS)
        r.raise_for_status()
        self.headers = {"Authorization": "Bearer " + r.json()["access_token"]}

    def count(self, state):
        if self.mono:
            return int(self.compose("exec","-T","monolith_db","psql","-U","admin","-d","city","-Atc",
                           "SELECT count(*) FROM notification.messages WHERE status='" + state + "'"))
        return int(self.compose("exec","-T","notification_service","python","-c",
                   "import sqlite3; print(sqlite3.connect('/data/notifications.db').execute("
                   + repr("SELECT count(*) FROM notifications WHERE status='" + state + "'") + ").fetchone()[0])"))

    def wait(self, state, target):
        for _ in range(90):
            if self.count(state) == target:
                return
            time.sleep(1)
        raise RuntimeError((self.name, state, target))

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
        failed = self.count("failed")
        self.compose("stop","mailbox")
        try:
            r = httpx.post(self.url + "/api/utility/issues",headers=self.headers,json=BODY,timeout=30)
            assert r.status_code == 201, r.text
            issue = r.json()
            self.wait("failed", failed+1)
            saved = httpx.get(self.url+f"/api/utility/issues/{issue['id']}",headers=self.headers)
            assert saved.status_code == 200 and saved.json()["status"] == "new"
            return dict(http=r.status_code,id=issue["id"],status=issue["status"],history=len(issue["history"]),read=saved.status_code,failed_delta=1)
        finally:
            self.compose("start","mailbox")

if __name__ == "__main__":
    stands = [Stand(False),Stand(True)]
    for s in stands:
        s.login()
        old=s.count("sent")
        asyncio.run(s.batch(10))
        s.wait("sent",old+10)
    with open("measurements.csv","w",newline="") as f:
        out=csv.writer(f)
        out.writerow(["architecture","run","requests","mean_ms","rps","p95_ms","stack_MiB"])
        for run in range(1,4):
            for s in (stands if run%2 else stands[::-1]):
                old=s.count("sent")
                latency,rps,p95=asyncio.run(s.batch(200))
                s.wait("sent",old+200)
                row=[s.name,run,200,*[round(x,2) for x in (latency,rps,p95,s.memory())]]
                print(row,flush=True)
                out.writerow(row); f.flush()
    Path("failure.json").write_text(json.dumps({s.name:s.failure() for s in stands},indent=2))
