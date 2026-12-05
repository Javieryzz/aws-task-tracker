from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_crud_task():
    create_res = client.post(
        "/tasks",
        json={"title": "Deploy to AWS", "description": "Setup EC2 and RDS", "status": "pending"},
    )
    assert create_res.status_code == 201
    task = create_res.json()
    task_id = task["id"]
    assert task["title"] == "Deploy to AWS"

    list_res = client.get("/tasks")
    assert list_res.status_code == 200
    assert any(item["id"] == task_id for item in list_res.json())

    update_res = client.put(f"/tasks/{task_id}", json={"status": "done"})
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "done"

    delete_res = client.delete(f"/tasks/{task_id}")
    assert delete_res.status_code == 204

    get_res = client.get(f"/tasks/{task_id}")
    assert get_res.status_code == 404
