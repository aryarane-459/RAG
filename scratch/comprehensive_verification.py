import os
from dotenv import load_dotenv
load_dotenv()

from fastapi.testclient import TestClient
from main import app
from auth import create_access_token

client = TestClient(app)

# 1. Authenticate as admin (uid=1)
admin_token = create_access_token(uid=1, role="admin")
client.cookies.set("access_token", admin_token)

student_db_id = "c2dd77fb-baad-40fb-bedb-3d68d4ac14bd"
netflix_db_id = "8db25a85-af6d-4b5f-b31d-c2dd75154273"

print("==================================================")
print("TEST 1: Question explicitly available in Student/RAG chunks (via /ask)")
print("Question: 'What is the aim of Experiment 8?'")
resp1 = client.post("/ask", json={"question": "What is the aim of Experiment 8?", "database_id": student_db_id})
print("Status:", resp1.status_code)
ans1 = resp1.json().get("answer", "")
print("Answer:", ans1)
assert resp1.status_code == 200
assert "Laghu" in ans1 or "Guru" in ans1 or "Python" in ans1

print("\n==================================================")
print("TEST 2: Question requiring multiple chunks in Student/RAG (via /ask)")
print("Question: 'What is the formula for the number of patterns in Experiment 8?'")
resp2 = client.post("/ask", json={"question": "What is the formula for the number of patterns in Experiment 8?", "database_id": student_db_id})
print("Status:", resp2.status_code)
ans2 = resp2.json().get("answer", "")
print("Answer:", ans2)
assert resp2.status_code == 200
assert "2" in ans2 or "pattern" in ans2.lower()

print("\n==================================================")
print("TEST 3: Question NOT present in chunks (e.g., Rahul's CGPA)")
print("Question: 'What is Rahul's CGPA?'")
resp3 = client.post("/ask", json={"question": "What is Rahul's CGPA?", "database_id": student_db_id})
print("Status:", resp3.status_code)
ans3 = resp3.json().get("answer", "")
print("Answer:", ans3)
assert resp3.status_code == 200
assert "could not find sufficient information" in ans3.lower()

print("\n==================================================")
print("TEST 4: Unrelated question (e.g., weather in Tokyo)")
print("Question: 'What is the current weather in Tokyo?'")
resp4 = client.post("/ask", json={"question": "What is the current weather in Tokyo?", "database_id": student_db_id})
print("Status:", resp4.status_code)
ans4 = resp4.json().get("answer", "")
print("Answer:", ans4)
assert resp4.status_code == 200
assert "could not find sufficient information" in ans4.lower()

print("\n==================================================")
print("TEST 5: Calling /ask-database with Student DB ID (routes to RAG safely)")
print("Question: 'What is the aim of Experiment 8?'")
resp5 = client.post("/ask-database", json={"database_id": student_db_id, "question": "What is the aim of Experiment 8?"})
print("Status:", resp5.status_code)
data5 = resp5.json()
print("Success:", data5.get("success"))
print("Answer:", data5.get("answer"))
assert resp5.status_code == 200
assert data5.get("success") is True
assert "Laghu" in data5.get("answer", "") or "Guru" in data5.get("answer", "") or "Python" in data5.get("answer", "")

print("\n==================================================")
print("TEST 6: Calling /ask-database with Netflix DB ID (Text-to-SQL)")
print("Question: 'How many movies are directed by Kirsten Johnson?'")
resp6 = client.post("/ask-database", json={"database_id": netflix_db_id, "question": "How many movies are directed by Kirsten Johnson?"})
print("Status:", resp6.status_code)
data6 = resp6.json()
print("SQL Query:", data6.get("sql_query"))
print("Results:", data6.get("results"))
print("Answer:", data6.get("answer"))
assert resp6.status_code == 200
assert data6.get("success") is True
assert data6.get("sql_query") is not None and len(data6.get("sql_query")) > 0

print("\n==================================================")
print("TEST 7: Authorization - Normal user without document access")
normal_token = create_access_token(uid=99999, role="data_analyst")
client.cookies.set("access_token", normal_token)
resp7 = client.post("/ask", json={"question": "What is the aim of Experiment 8?", "pdf_id": 4})
print("Status (expected 403):", resp7.status_code)
assert resp7.status_code == 403

print("\n==================================================")
print("ALL VERIFICATION TESTS COMPLETED SUCCESSFULLY!")
