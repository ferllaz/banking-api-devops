def create_user(client, username = "test_user"):
    response = client.post(
        "/api/users",
        json = {"username": username}
    )
    assert response.status_code == 200
    return response.json()

def test_create_user(client):
    user = create_user(client)
    assert user["id"] is not None
    assert user["username"] == "test_user"
    assert user["balance"] == 5000.0

def test_create_existing_user(client):
    first_user = create_user(client, "same_user")
    second_user = create_user(client, "same_user")
    assert first_user["id"] == second_user["id"]

def test_get_user(client):
    user = create_user(client)
    response = client.get(f"/api/user/{user['id']}")
    assert response.status_code == 200
    assert response.json()['username'] == "test_user"

def test_get_noneexistent_user(client):
    response = client.get(f"/api/user/9999")
    assert response.status_code == 404
    assert response.json()["detail"] == "user not found"

def test_deposit(client):
    user = create_user(client)
    response = client.post(
        "/api/deposit",
        json = {"user_id": user["id"], "amount": 1000.0}
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Success"
    assert response.json()["new_balance"] == 6000.0

def test_deposit_nonexistent_user(client):
        response = client.post(
            "/api/deposit",
            json = {"user_id": 9999, "amount": 1000.0}
        )
        assert response.status_code == 404
        assert response.json()["detail"] == "user not found"

def test_withdraw(client):
    user = create_user(client)
    response = client.post(
        "/api/withdraw",
        json = {"user_id": user["id"], "amount": 2000.0}
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Success"
    assert response.json()["new_balance"] == 3000.0

def test_withdraw_more_than_balance(client):
    user = create_user(client)
    response = client.post(
        "/api/withdraw",
        json = {"user_id": user["id"], "amount": 6000.0}
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "u haven't money"

def test_withdraw_nonexistent_user(client):
    response = client.post(
        "/api/withdraw",
        json = {"user_id": 9999, "amount": 1000.0}
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "user not found"

def test_update_balance(client):
    user = create_user(client)
    client.post(
        "/api/deposit",
        json = {"user_id": user["id"], "amount": 1000.0}
    )
    response = client.post(
        "/api/withdraw",
        json = {"user_id": user["id"], "amount": 2000.0}
    )
    assert response.status_code == 200
    assert response.json()["new_balance"] == 4000.0

def test_update_negative_balance(client):
    user = create_user(client)
    response = client.post(
        "/api/withdraw",
        json={"user_id": user["id"], "amount": 6000.0}
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "u haven't money"

def test_update_nonexistent_user(client):
    response = client.post(
        "/api/withdraw",
        json={"user_id": 9999, "amount": 1000.0}
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "user not found"

def test_balance_after_multiple_operations(client):
    user = create_user(client)
    client.post("/api/deposit", json={
        "user_id": user["id"],"amount": 1000
    })
    client.post("/api/withdraw", json={
        "user_id": user["id"],"amount": 500
    })
    client.post("/api/deposit", json={
        "user_id": user["id"],"amount": 200
    })
    response = client.get(f"/api/user/{user['id']}")
    
    assert response.status_code == 200
    assert response.json()["balance"] == 5700.0

def test_get_transactions(client):
    user = create_user(client)
    client.post("/api/deposit", json={
        "user_id": user["id"],"amount": 1000
    })
    client.post("/api/withdraw", json={
        "user_id": user["id"],"amount": 500
    })
    response = client.get(f"/api/transactions/{user['id']}")
    assert response.status_code == 200
    transactions = response.json()
    assert len(transactions) == 2
    assert transactions[0]["amount"] == 1000.0

def test_get_transactions_nonexistent_user(client):
    response = client.get(f"/api/transactions/9999")
    assert response.status_code == 200
    assert response.json() == []


def test_full_banking_lifecycle(client):
    user = create_user(client)
    assert user["balance"] == 5000.0
    response = client.post("/api/deposit", json={
        "user_id": user["id"],
        "amount": 1500.0
    })
    assert response.status_code == 200
    response = client.post("/api/withdraw", json={
        "user_id": user["id"],
        "amount": 2000.0
    })
    assert response.status_code == 200
    assert response.json()["new_balance"] == 4500.0
    response = client.post("/api/deposit", json={
        "user_id": user["id"],
        "amount": 500.0
    })
    assert response.status_code == 200
    response = client.get(f"/api/user/{user['id']}")
    assert response.status_code == 200
    assert response.json()["balance"] == 5000.0
    response = client.get(f"/api/transactions/{user['id']}")
    assert response.status_code == 200
    transactions = response.json()
    assert len(transactions) == 3
    assert [t["amount"] for t in transactions] == [1500.0, 2000.0, 500.0]
    response = client.put(
        f"/api/update_balance/{user['id']}",
        params={"new_balance": 10000}
    )
    assert response.status_code == 200
    response = client.get(f"/api/user/{user['id']}")
    assert response.status_code == 200
    assert response.json()["balance"] == 10000.0
    response = client.delete(f"/api/delete/{user['id']}")
    assert response.status_code == 200
    response = client.get(f"/api/user/{user['id']}")
    assert response.status_code == 404
    assert response.json()["detail"] == "user not found"
    response = client.get(f"/api/transactions/{user['id']}")
    assert response.status_code == 200
    assert response.json() == []
    