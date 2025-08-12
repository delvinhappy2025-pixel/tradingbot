import unittest
from fastapi.testclient import TestClient
from backend.indicators import calculate_rsi
from backend.main import app

@app.get("/")
async def root():
    return {"message": "Hello, World"}


class TestMainAPI(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def test_read_root(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"message": "Hello, world!"})

    def test_read_item_valid(self):
        response = self.client.get("/items/5")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"item_id": 5, "name": "Item 5"})

    def test_read_item_invalid(self):
        response = self.client.get("/items/-1")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"detail": "Invalid item ID"})

    def test_create_item(self):
        item_data = {"name": "NewItem", "price": 99.99, "in_stock": False}
        response = self.client.post("/items/", json=item_data)
        self.assertEqual(response.status_code, 200)
        json_response = response.json()
        self.assertEqual(json_response["item_id"], 124)
        self.assertEqual(json_response["name"], item_data["name"])
        self.assertEqual(json_response["price"], item_data["price"])
        self.assertEqual(json_response["in_stock"], item_data["in_stock"])

if __name__ == "__main__":
    unittest.main()
