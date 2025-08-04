from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime
import asyncio
import json

# Odoo integration
import xmlrpc.client
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.utils import PlotlyJSONEncoder

# Gemini integration
from emergentintegrations.llm.chat import LlmChat, UserMessage

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Odoo Connection Manager
class OdooConnector:
    def __init__(self):
        self.host = os.environ.get('ODOO_HOST', '')
        self.database = os.environ.get('ODOO_DATABASE', '')
        self.username = os.environ.get('ODOO_USERNAME', '')
        self.password = os.environ.get('ODOO_PASSWORD', '')
        self.port = os.environ.get('ODOO_PORT', '8069')
        
        if not all([self.host, self.database, self.username, self.password]):
            logger.warning("Odoo credentials not configured. Some features will not work.")
            self.connected = False
        else:
            self.connected = True
            
    def get_connection(self):
        if not self.connected:
            raise HTTPException(status_code=500, detail="Odoo connection not configured")
            
        try:
            common = xmlrpc.client.ServerProxy(f'{self.host}:{self.port}/xmlrpc/2/common')
            uid = common.authenticate(self.database, self.username, self.password, {})
            
            if not uid:
                raise HTTPException(status_code=401, detail="Odoo authentication failed")
                
            models = xmlrpc.client.ServerProxy(f'{self.host}:{self.port}/xmlrpc/2/object')
            return models, uid
        except Exception as e:
            logger.error(f"Odoo connection error: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Odoo connection failed: {str(e)}")

    def execute_query(self, model: str, method: str = 'search_read', domain: list = [], fields: list = []):
        """Execute Odoo query with error handling"""
        try:
            models, uid = self.get_connection()
            result = models.execute_kw(
                self.database, uid, self.password,
                model, method, domain, {'fields': fields} if fields else {}
            )
            return result
        except Exception as e:
            logger.error(f"Odoo query error: {str(e)}")
            return []

odoo_connector = OdooConnector()

# Gemini Chat Manager
class GeminiChatManager:
    def __init__(self):
        self.api_key = os.environ.get('GEMINI_API_KEY', '')
        
    def get_chat_instance(self, session_id: str):
        if not self.api_key:
            raise HTTPException(status_code=500, detail="Gemini API key not configured")
            
        system_message = """You are an expert Odoo business analyst assistant. You help users analyze their business data through natural language queries. 

Your capabilities include:
1. Generating sales reports, profit/loss analysis, inventory levels
2. Creating data visualizations and charts
3. Answering complex business questions
4. Filtering data based on natural language criteria

When users ask for reports or data analysis, extract the key parameters like:
- Date ranges
- Product categories
- Customer segments
- Report types (sales, profit, inventory, etc.)

Always provide clear, actionable insights from the data."""
        
        chat = LlmChat(
            api_key=self.api_key,
            session_id=session_id,
            system_message=system_message
        ).with_model("gemini", "gemini-2.5-pro-preview-05-06")
        
        return chat

gemini_manager = GeminiChatManager()

# Models
class ChatMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    user_message: str
    ai_response: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    data_type: Optional[str] = None  # 'text', 'chart', 'report'
    chart_data: Optional[Dict[str, Any]] = None

class ChatMessageCreate(BaseModel):
    session_id: str
    user_message: str

class ChatSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    title: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_activity: datetime = Field(default_factory=datetime.utcnow)

class OdooQuery(BaseModel):
    query_type: str  # 'sales', 'profit', 'inventory', 'custom'
    filters: Dict[str, Any] = {}
    date_range: Optional[Dict[str, str]] = None

# Utility functions for data analysis
def generate_sales_chart(sales_data: list) -> dict:
    """Generate sales chart data"""
    if not sales_data:
        return {}
    
    df = pd.DataFrame(sales_data)
    
    # Create a sample chart (adjust based on actual Odoo data structure)
    fig = px.line(df, x='date_order', y='amount_total', 
                  title='Sales Over Time',
                  labels={'amount_total': 'Sales Amount', 'date_order': 'Date'})
    
    return json.loads(fig.to_json())

def generate_profit_chart(data: list) -> dict:
    """Generate profit/loss chart"""
    if not data:
        return {}
    
    # Sample profit chart logic
    fig = go.Figure()
    fig.add_trace(go.Bar(name='Revenue', x=['Q1', 'Q2', 'Q3', 'Q4'], y=[100000, 120000, 110000, 130000]))
    fig.add_trace(go.Bar(name='Costs', x=['Q1', 'Q2', 'Q3', 'Q4'], y=[80000, 85000, 90000, 95000]))
    
    fig.update_layout(title='Profit/Loss Analysis', barmode='group')
    
    return json.loads(fig.to_json())

def analyze_natural_language_query(user_query: str) -> OdooQuery:
    """Parse natural language query to extract Odoo query parameters"""
    query_lower = user_query.lower()
    
    # Simple keyword-based analysis (in production, use more sophisticated NLP)
    if any(word in query_lower for word in ['sales', 'revenue', 'orders']):
        query_type = 'sales'
    elif any(word in query_lower for word in ['profit', 'loss', 'margin']):
        query_type = 'profit'
    elif any(word in query_lower for word in ['inventory', 'stock', 'products']):
        query_type = 'inventory'
    else:
        query_type = 'custom'
    
    # Extract date filters
    filters = {}
    date_range = None
    
    if 'last month' in query_lower:
        date_range = {'period': 'last_month'}
    elif 'this year' in query_lower:
        date_range = {'period': 'this_year'}
    elif 'last year' in query_lower:
        date_range = {'period': 'last_year'}
    
    return OdooQuery(query_type=query_type, filters=filters, date_range=date_range)

# API Routes
@api_router.get("/")
async def root():
    return {"message": "Odoo Chatbot API Ready"}

@api_router.post("/chat", response_model=ChatMessage)
async def chat_with_bot(message: ChatMessageCreate):
    """Main chat endpoint that processes user queries"""
    try:
        # Create new session if needed
        session = await db.chat_sessions.find_one({"session_id": message.session_id})
        if not session:
            new_session = ChatSession(session_id=message.session_id, title=message.user_message[:50])
            # Insert without _id field to avoid serialization issues
            session_dict = new_session.dict()
            await db.chat_sessions.insert_one(session_dict)
        else:
            # Update last activity
            await db.chat_sessions.update_one(
                {"session_id": message.session_id},
                {"$set": {"last_activity": datetime.utcnow()}}
            )
        
        # Analyze the query
        parsed_query = analyze_natural_language_query(message.user_message)
        
        # Get relevant data from Odoo
        chart_data = None
        data_type = "text"
        
        if parsed_query.query_type == 'sales':
            sales_data = odoo_connector.execute_query(
                'sale.order', 
                'search_read',
                [],
                ['name', 'date_order', 'amount_total', 'state']
            )
            if sales_data:
                chart_data = generate_sales_chart(sales_data)
                data_type = "chart"
                
        elif parsed_query.query_type == 'profit':
            # Get profit data (simplified)
            profit_data = []  # Would fetch actual profit data
            chart_data = generate_profit_chart(profit_data)
            data_type = "chart"
            
        elif parsed_query.query_type == 'inventory':
            inventory_data = odoo_connector.execute_query(
                'product.product',
                'search_read',
                [],
                ['name', 'qty_available', 'list_price']
            )
            # Process inventory data...
        
        # Get AI response using Gemini
        try:
            chat = gemini_manager.get_chat_instance(message.session_id)
            
            # Enhance user message with context
            context_message = f"User query: {message.user_message}"
            if parsed_query.query_type != 'custom':
                context_message += f"\nQuery type detected: {parsed_query.query_type}"
            
            user_msg = UserMessage(text=context_message)
            ai_response = await chat.send_message(user_msg)
            
        except Exception as e:
            logger.error(f"Gemini API error: {str(e)}")
            ai_response = "I'm sorry, I'm having trouble connecting to the AI service right now. Please try again later."
        
        # Store conversation in database
        chat_message = ChatMessage(
            session_id=message.session_id,
            user_message=message.user_message,
            ai_response=ai_response,
            data_type=data_type,
            chart_data=chart_data
        )
        
        # Insert without _id field to avoid serialization issues
        message_dict = chat_message.dict()
        await db.chat_messages.insert_one(message_dict)
        return chat_message
        
    except Exception as e:
        logger.error(f"Chat error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/sessions")
async def get_sessions():
    """Get all chat sessions"""
    sessions = await db.chat_sessions.find({}, {"_id": 0}).sort("last_activity", -1).to_list(100)
    return sessions

@api_router.get("/sessions/{session_id}/messages")
async def get_session_messages(session_id: str):
    """Get all messages for a session"""
    messages = await db.chat_messages.find({"session_id": session_id}, {"_id": 0}).sort("timestamp", 1).to_list(1000)
    return messages

@api_router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a chat session and its messages"""
    await db.chat_messages.delete_many({"session_id": session_id})
    await db.chat_sessions.delete_one({"session_id": session_id})
    return {"message": "Session deleted"}

@api_router.get("/odoo/test")
async def test_odoo_connection():
    """Test Odoo connection"""
    try:
        if not odoo_connector.connected:
            return {"status": "error", "message": "Odoo credentials not configured"}
        
        # Test query
        result = odoo_connector.execute_query('res.partner', 'search_read', [], ['name'])
        return {
            "status": "success", 
            "message": f"Connected successfully. Found {len(result)} partners."
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@api_router.get("/reports/sales")
async def get_sales_report(period: str = "this_month"):
    """Generate sales report"""
    try:
        sales_data = odoo_connector.execute_query(
            'sale.order',
            'search_read',
            [],
            ['name', 'date_order', 'amount_total', 'state', 'partner_id']
        )
        
        chart_data = generate_sales_chart(sales_data)
        
        return {
            "data": sales_data,
            "chart": chart_data,
            "summary": {
                "total_orders": len(sales_data),
                "total_amount": sum(order.get('amount_total', 0) for order in sales_data)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)