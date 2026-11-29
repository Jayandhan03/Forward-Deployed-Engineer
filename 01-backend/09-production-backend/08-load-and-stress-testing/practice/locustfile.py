"""Locust load test definition (NOT executed in this repo's daily run; `pip install locust` first).

Run the web UI:   locust -f locustfile.py --host https://staging.example.com      then open http://localhost:8089
Headless (CI):    locust -f locustfile.py --host https://staging.example.com --headless -u 200 -r 20 -t 5m \
                         --csv results --exit-code-on-error 1
  -u = peak concurrent users, -r = users started per second (ramp), -t = duration.

Model REAL behaviour: weighted tasks, think time, login once per user, unique data per user.
"""

from locust import HttpUser, between, task


class ApiUser(HttpUser):
    wait_time = between(1, 3)                            # think time between actions, like a human

    def on_start(self):
        r = self.client.post("/auth/login", json={"email": "loadtest@example.com", "password": "from-env-not-code"})
        self.headers = {"Authorization": f"Bearer {r.json().get('access_token', '')}"}

    @task(10)                                            # 10x more common than the heavy task
    def list_items(self):
        self.client.get("/items?limit=20", headers=self.headers, name="/items")      # name= groups URLs in the report

    @task(3)
    def view_item(self):
        self.client.get("/items/1", headers=self.headers, name="/items/{id}")

    @task(1)
    def create_order(self):
        with self.client.post("/orders", json={"item_id": 1, "qty": 1}, headers=self.headers,
                              catch_response=True) as resp:
            if resp.status_code != 201:
                resp.failure(f"expected 201, got {resp.status_code}")                # your own pass/fail rules
