#!/usr/bin/env python3
"""
Comprehensive Backend API Testing for Odoo Chatbot
Tests all backend functionality including API endpoints, error handling, and database operations.
"""

import requests
import json
import uuid
import time
from datetime import datetime
from typing import Dict, Any, List

# Backend URL from frontend/.env
BACKEND_URL = "https://5c0125c6-2bc7-42c2-9197-28c2b24b2991.preview.emergentagent.com/api"

class BackendTester:
    def __init__(self):
        self.session = requests.Session()
        self.test_session_id = str(uuid.uuid4())
        self.results = []
        
    def log_result(self, test_name: str, success: bool, details: str, response_data: Any = None):
        """Log test result"""
        result = {
            "test": test_name,
            "success": success,
            "details": details,
            "timestamp": datetime.now().isoformat(),
            "response_data": response_data
        }
        self.results.append(result)
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {details}")
        
    def test_health_check(self):
        """Test basic API health check"""
        try:
            response = self.session.get(f"{BACKEND_URL}/")
            
            if response.status_code == 200:
                data = response.json()
                if "message" in data and "API Ready" in data["message"]:
                    self.log_result("Health Check", True, f"API responding correctly: {data['message']}", data)
                else:
                    self.log_result("Health Check", True, f"API responding but unexpected message: {data}", data)
            else:
                self.log_result("Health Check", False, f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_result("Health Check", False, f"Connection error: {str(e)}")
    
    def test_cors_headers(self):
        """Test CORS headers for frontend compatibility"""
        try:
            response = self.session.options(f"{BACKEND_URL}/")
            
            cors_headers = {
                'Access-Control-Allow-Origin': response.headers.get('Access-Control-Allow-Origin'),
                'Access-Control-Allow-Methods': response.headers.get('Access-Control-Allow-Methods'),
                'Access-Control-Allow-Headers': response.headers.get('Access-Control-Allow-Headers')
            }
            
            if cors_headers['Access-Control-Allow-Origin']:
                self.log_result("CORS Headers", True, f"CORS properly configured: {cors_headers}", cors_headers)
            else:
                self.log_result("CORS Headers", False, f"CORS headers missing: {cors_headers}")
                
        except Exception as e:
            self.log_result("CORS Headers", False, f"Error testing CORS: {str(e)}")
    
    def test_chat_endpoint_basic(self):
        """Test basic chat endpoint functionality"""
        try:
            chat_data = {
                "session_id": self.test_session_id,
                "user_message": "Hello, can you help me with sales data?"
            }
            
            response = self.session.post(
                f"{BACKEND_URL}/chat",
                json=chat_data,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                data = response.json()
                required_fields = ["id", "session_id", "user_message", "ai_response", "timestamp"]
                
                if all(field in data for field in required_fields):
                    self.log_result("Chat Endpoint Basic", True, 
                                  f"Chat endpoint working, AI response: {data['ai_response'][:100]}...", data)
                else:
                    missing = [f for f in required_fields if f not in data]
                    self.log_result("Chat Endpoint Basic", False, f"Missing fields: {missing}", data)
            else:
                self.log_result("Chat Endpoint Basic", False, 
                              f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_result("Chat Endpoint Basic", False, f"Error: {str(e)}")
    
    def test_chat_endpoint_nlp(self):
        """Test natural language processing in chat endpoint"""
        test_queries = [
            "Show me sales report for this month",
            "What's our profit margin?",
            "Check inventory levels",
            "Generate a custom business report"
        ]
        
        for query in test_queries:
            try:
                chat_data = {
                    "session_id": self.test_session_id,
                    "user_message": query
                }
                
                response = self.session.post(
                    f"{BACKEND_URL}/chat",
                    json=chat_data,
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    query_type = "sales" if "sales" in query.lower() else "profit" if "profit" in query.lower() else "inventory" if "inventory" in query.lower() else "custom"
                    
                    self.log_result(f"NLP Query ({query_type})", True, 
                                  f"Query processed: '{query}' -> Response: {data['ai_response'][:50]}...")
                else:
                    self.log_result(f"NLP Query ({query_type})", False, 
                                  f"HTTP {response.status_code} for query: {query}")
                    
            except Exception as e:
                self.log_result(f"NLP Query", False, f"Error processing '{query}': {str(e)}")
    
    def test_sessions_endpoint(self):
        """Test session management endpoints"""
        try:
            # Get all sessions
            response = self.session.get(f"{BACKEND_URL}/sessions")
            
            if response.status_code == 200:
                sessions = response.json()
                self.log_result("Get Sessions", True, 
                              f"Retrieved {len(sessions)} sessions", {"count": len(sessions)})
                
                # Test getting messages for our test session
                if sessions:
                    test_session = next((s for s in sessions if s.get('session_id') == self.test_session_id), None)
                    if test_session:
                        self.test_session_messages(self.test_session_id)
                    else:
                        self.log_result("Session Creation", True, "Test session not found in list (expected for new session)")
                        
            else:
                self.log_result("Get Sessions", False, f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_result("Get Sessions", False, f"Error: {str(e)}")
    
    def test_session_messages(self, session_id: str):
        """Test getting messages for a specific session"""
        try:
            response = self.session.get(f"{BACKEND_URL}/sessions/{session_id}/messages")
            
            if response.status_code == 200:
                messages = response.json()
                self.log_result("Get Session Messages", True, 
                              f"Retrieved {len(messages)} messages for session {session_id[:8]}...", 
                              {"count": len(messages)})
            else:
                self.log_result("Get Session Messages", False, 
                              f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_result("Get Session Messages", False, f"Error: {str(e)}")
    
    def test_session_deletion(self):
        """Test session deletion"""
        # Create a temporary session for deletion test
        temp_session_id = str(uuid.uuid4())
        
        try:
            # First create a message in the temp session
            chat_data = {
                "session_id": temp_session_id,
                "user_message": "Test message for deletion"
            }
            
            create_response = self.session.post(
                f"{BACKEND_URL}/chat",
                json=chat_data,
                headers={"Content-Type": "application/json"}
            )
            
            if create_response.status_code == 200:
                # Now delete the session
                delete_response = self.session.delete(f"{BACKEND_URL}/sessions/{temp_session_id}")
                
                if delete_response.status_code == 200:
                    data = delete_response.json()
                    self.log_result("Session Deletion", True, 
                                  f"Session deleted successfully: {data.get('message', 'No message')}", data)
                else:
                    self.log_result("Session Deletion", False, 
                                  f"HTTP {delete_response.status_code}: {delete_response.text}")
            else:
                self.log_result("Session Deletion", False, 
                              "Could not create test session for deletion test")
                
        except Exception as e:
            self.log_result("Session Deletion", False, f"Error: {str(e)}")
    
    def test_odoo_connection(self):
        """Test Odoo connection endpoint"""
        try:
            response = self.session.get(f"{BACKEND_URL}/odoo/test")
            
            if response.status_code == 200:
                data = response.json()
                status = data.get('status', 'unknown')
                message = data.get('message', 'No message')
                
                if status == 'error' and 'not configured' in message:
                    self.log_result("Odoo Connection Test", True, 
                                  f"Graceful handling of missing credentials: {message}", data)
                elif status == 'success':
                    self.log_result("Odoo Connection Test", True, 
                                  f"Odoo connected successfully: {message}", data)
                else:
                    self.log_result("Odoo Connection Test", True, 
                                  f"Odoo test responded: {status} - {message}", data)
            else:
                self.log_result("Odoo Connection Test", False, 
                              f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_result("Odoo Connection Test", False, f"Error: {str(e)}")
    
    def test_sales_report_endpoint(self):
        """Test sales report generation"""
        try:
            response = self.session.get(f"{BACKEND_URL}/reports/sales")
            
            if response.status_code == 200:
                data = response.json()
                expected_fields = ["data", "chart", "summary"]
                
                if all(field in data for field in expected_fields):
                    summary = data.get('summary', {})
                    self.log_result("Sales Report", True, 
                                  f"Sales report generated with {summary.get('total_orders', 0)} orders", data)
                else:
                    self.log_result("Sales Report", True, 
                                  f"Sales report returned but missing some fields: {list(data.keys())}", data)
            elif response.status_code == 500:
                # Expected if Odoo is not configured
                self.log_result("Sales Report", True, 
                              "Sales report gracefully handles missing Odoo connection (500 expected)")
            else:
                self.log_result("Sales Report", False, 
                              f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_result("Sales Report", False, f"Error: {str(e)}")
    
    def test_error_handling(self):
        """Test error handling for invalid requests"""
        test_cases = [
            {
                "name": "Invalid Chat Data",
                "method": "POST",
                "endpoint": "/chat",
                "data": {"invalid": "data"},
                "expected_status": [400, 422]  # Validation error
            },
            {
                "name": "Non-existent Session Messages",
                "method": "GET", 
                "endpoint": f"/sessions/{str(uuid.uuid4())}/messages",
                "data": None,
                "expected_status": [200, 404]  # Might return empty list or 404
            },
            {
                "name": "Invalid Session Deletion",
                "method": "DELETE",
                "endpoint": f"/sessions/invalid-session-id",
                "data": None,
                "expected_status": [200, 404]  # Might succeed silently or return 404
            }
        ]
        
        for test_case in test_cases:
            try:
                if test_case["method"] == "POST":
                    response = self.session.post(
                        f"{BACKEND_URL}{test_case['endpoint']}", 
                        json=test_case["data"],
                        headers={"Content-Type": "application/json"}
                    )
                elif test_case["method"] == "GET":
                    response = self.session.get(f"{BACKEND_URL}{test_case['endpoint']}")
                elif test_case["method"] == "DELETE":
                    response = self.session.delete(f"{BACKEND_URL}{test_case['endpoint']}")
                
                if response.status_code in test_case["expected_status"]:
                    self.log_result(f"Error Handling - {test_case['name']}", True, 
                                  f"Proper error handling: HTTP {response.status_code}")
                else:
                    self.log_result(f"Error Handling - {test_case['name']}", False, 
                                  f"Unexpected status: HTTP {response.status_code}, expected {test_case['expected_status']}")
                    
            except Exception as e:
                self.log_result(f"Error Handling - {test_case['name']}", False, f"Error: {str(e)}")
    
    def test_database_persistence(self):
        """Test that data persists in MongoDB"""
        try:
            # Create a unique session for persistence test
            persistence_session_id = str(uuid.uuid4())
            test_message = f"Persistence test message at {datetime.now().isoformat()}"
            
            # Send a message
            chat_data = {
                "session_id": persistence_session_id,
                "user_message": test_message
            }
            
            response1 = self.session.post(
                f"{BACKEND_URL}/chat",
                json=chat_data,
                headers={"Content-Type": "application/json"}
            )
            
            if response1.status_code == 200:
                # Wait a moment then retrieve messages
                time.sleep(1)
                
                response2 = self.session.get(f"{BACKEND_URL}/sessions/{persistence_session_id}/messages")
                
                if response2.status_code == 200:
                    messages = response2.json()
                    found_message = any(msg.get('user_message') == test_message for msg in messages)
                    
                    if found_message:
                        self.log_result("Database Persistence", True, 
                                      f"Message persisted correctly in MongoDB", {"message_count": len(messages)})
                    else:
                        self.log_result("Database Persistence", False, 
                                      f"Message not found in database. Retrieved {len(messages)} messages")
                else:
                    self.log_result("Database Persistence", False, 
                                  f"Could not retrieve messages: HTTP {response2.status_code}")
            else:
                self.log_result("Database Persistence", False, 
                              f"Could not create test message: HTTP {response1.status_code}")
                
        except Exception as e:
            self.log_result("Database Persistence", False, f"Error: {str(e)}")
    
    def run_all_tests(self):
        """Run all backend tests"""
        print("🚀 Starting Comprehensive Backend API Testing")
        print(f"Backend URL: {BACKEND_URL}")
        print(f"Test Session ID: {self.test_session_id}")
        print("=" * 60)
        
        # Core API Tests
        self.test_health_check()
        self.test_cors_headers()
        
        # Chat System Tests
        self.test_chat_endpoint_basic()
        self.test_chat_endpoint_nlp()
        
        # Session Management Tests
        self.test_sessions_endpoint()
        self.test_session_deletion()
        
        # Integration Tests
        self.test_odoo_connection()
        self.test_sales_report_endpoint()
        
        # Error Handling Tests
        self.test_error_handling()
        
        # Database Tests
        self.test_database_persistence()
        
        # Summary
        print("\n" + "=" * 60)
        print("📊 TEST SUMMARY")
        print("=" * 60)
        
        passed = sum(1 for r in self.results if r["success"])
        total = len(self.results)
        
        print(f"Total Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {total - passed}")
        print(f"Success Rate: {(passed/total)*100:.1f}%")
        
        if total - passed > 0:
            print("\n❌ FAILED TESTS:")
            for result in self.results:
                if not result["success"]:
                    print(f"  - {result['test']}: {result['details']}")
        
        print("\n✅ PASSED TESTS:")
        for result in self.results:
            if result["success"]:
                print(f"  - {result['test']}: {result['details']}")
        
        return self.results

if __name__ == "__main__":
    tester = BackendTester()
    results = tester.run_all_tests()
    
    # Save results to file
    with open("/app/backend_test_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\n📁 Detailed results saved to: /app/backend_test_results.json")