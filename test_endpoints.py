import requests
import json
import time

BASE_URL = "http://127.0.0.1:5001"

def test_login_success():
    print("Testing Login (Admin)...")
    url = f"{BASE_URL}/login"
    data = {"username": "admin@test.com", "password": "admin123"}
    response = requests.post(url, data=data, allow_redirects=False)
    assert response.status_code == 302
    assert "adminStudents" in response.headers['Location']
    print("Login Success (Admin) PASSED")

def test_login_fail():
    print("Testing Login (Incorrect Credentials)...")
    url = f"{BASE_URL}/login"
    data = {"username": "wrong@test.com", "password": "wrongpassword"}
    response = requests.post(url, data=data, allow_redirects=False)
    assert response.status_code == 302
    assert response.headers['Location'] == "/"
    print("Login Fail PASSED")

def test_admin_students():
    print("Testing Admin Students Page...")
    response = requests.get(f"{BASE_URL}/adminStudents")
    assert response.status_code == 200
    assert "Students" in response.text
    print("Admin Students Page PASSED")

def test_insert_student():
    print("Testing Insert Student...")
    url = f"{BASE_URL}/insertStudent"
    data = {"username": "newstudent", "email": "new@student.com", "password": "password123"}
    response = requests.post(url, data=data, allow_redirects=False)
    assert response.status_code == 302
    print("Insert Student PASSED")

def test_exam_flow():
    print("Testing Exam Flow...")
    # Mocking student login first
    requests.post(f"{BASE_URL}/login", data={"username": "student@test.com", "password": "student123"})
    
    # Test Rules
    response = requests.get(f"{BASE_URL}/rules")
    assert response.status_code == 200
    
    # Test System Check
    url = f"{BASE_URL}/systemCheck"
    data = {"input": "Available;Available;Available"}
    response = requests.post(url, json=data)
    assert response.status_code == 200
    assert response.json()['output'] == 'exam'
    
    # Test Exam Action (Finish Exam)
    url = f"{BASE_URL}/exam"
    data = {"input": "10"} # 10 correct answers
    response = requests.post(url, json=data)
    assert response.status_code == 200
    assert "output" in response.json()
    print("Exam Flow PASSED")

if __name__ == "__main__":
    test_login_success()
    test_login_fail()
    test_admin_students()
    test_insert_student()
    test_exam_flow()
    print("\nAll baseline tests PASSED!")
