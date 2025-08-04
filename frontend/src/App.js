import React, { useState, useEffect, useRef } from 'react';
import './App.css';
import axios from 'axios';
import { v4 as uuidv4 } from 'uuid';
import { 
  Send, 
  MessageSquare, 
  Plus, 
  Trash2, 
  BarChart3, 
  TrendingUp,
  Database,
  Bot,
  User
} from 'lucide-react';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const App = () => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [sessions, setSessions] = useState([]);
  const [currentSession, setCurrentSession] = useState(null);
  const [odooStatus, setOdooStatus] = useState('unknown');
  const messagesEndRef = useRef(null);

  // Initialize session
  useEffect(() => {
    createNewSession();
    loadSessions();
    checkOdooStatus();
  }, []);

  // Scroll to bottom when new messages
  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const checkOdooStatus = async () => {
    try {
      const response = await axios.get(`${API}/odoo/test`);
      setOdooStatus(response.data.status);
    } catch (error) {
      setOdooStatus('error');
    }
  };

  const createNewSession = () => {
    const sessionId = uuidv4();
    setCurrentSession(sessionId);
    setMessages([]);
  };

  const loadSessions = async () => {
    try {
      const response = await axios.get(`${API}/sessions`);
      setSessions(response.data);
    } catch (error) {
      console.error('Error loading sessions:', error);
    }
  };

  const loadSessionMessages = async (sessionId) => {
    try {
      const response = await axios.get(`${API}/sessions/${sessionId}/messages`);
      setMessages(response.data);
      setCurrentSession(sessionId);
    } catch (error) {
      console.error('Error loading messages:', error);
    }
  };

  const deleteSession = async (sessionId) => {
    try {
      await axios.delete(`${API}/sessions/${sessionId}`);
      loadSessions();
      if (currentSession === sessionId) {
        createNewSession();
      }
    } catch (error) {
      console.error('Error deleting session:', error);
    }
  };

  const sendMessage = async () => {
    if (!input.trim() || loading) return;

    const userMessage = input;
    setInput('');
    setLoading(true);

    // Add user message to UI immediately
    const tempMessage = {
      id: Date.now(),
      user_message: userMessage,
      ai_response: '',
      timestamp: new Date().toISOString(),
      data_type: 'text'
    };
    setMessages(prev => [...prev, tempMessage]);

    try {
      const response = await axios.post(`${API}/chat`, {
        session_id: currentSession,
        user_message: userMessage
      });

      // Update with actual response
      setMessages(prev => 
        prev.map(msg => 
          msg.id === tempMessage.id ? response.data : msg
        )
      );
      
      loadSessions(); // Refresh sessions list
    } catch (error) {
      console.error('Error sending message:', error);
      // Update with error message
      setMessages(prev =>
        prev.map(msg =>
          msg.id === tempMessage.id 
            ? { ...msg, ai_response: 'Sorry, I encountered an error. Please try again.' }
            : msg
        )
      );
    } finally {
      setLoading(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const renderMessage = (message) => {
    return (
      <div key={message.id} className="mb-6">
        {/* User Message */}
        <div className="flex items-start mb-3">
          <div className="flex-shrink-0 w-8 h-8 bg-blue-500 rounded-full flex items-center justify-center mr-3">
            <User size={16} className="text-white" />
          </div>
          <div className="flex-1 bg-gray-100 rounded-lg p-3">
            <p className="text-gray-800">{message.user_message}</p>
          </div>
        </div>

        {/* AI Response */}
        {message.ai_response && (
          <div className="flex items-start">
            <div className="flex-shrink-0 w-8 h-8 bg-green-500 rounded-full flex items-center justify-center mr-3">
              <Bot size={16} className="text-white" />
            </div>
            <div className="flex-1 bg-white rounded-lg p-3 border">
              <p className="text-gray-800 mb-3">{message.ai_response}</p>
              
              {/* Chart placeholder - will add back later */}
              {message.data_type === 'chart' && message.chart_data && (
                <div className="mt-4 p-4 bg-gray-100 rounded-lg">
                  <p className="text-gray-600">📊 Chart data available - Chart rendering will be added soon</p>
                  <pre className="text-xs text-gray-500 mt-2 overflow-auto">
                    {JSON.stringify(message.chart_data, null, 2).substring(0, 200)}...
                  </pre>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    );
  };

  const getSampleQueries = () => [
    "Show me sales report for this month",
    "What's our profit margin this year?",
    "Display inventory levels for all products", 
    "Generate a sales trend analysis",
    "Show me top performing products",
    "What are our expenses this quarter?"
  ];

  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <div className="w-64 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200">
          <div className="flex items-center mb-4">
            <Database className="mr-2 text-blue-500" size={24} />
            <h1 className="text-xl font-bold">Odoo Chatbot</h1>
          </div>
          
          {/* Odoo Status */}
          <div className="flex items-center text-sm">
            <div className={`w-2 h-2 rounded-full mr-2 ${
              odooStatus === 'success' ? 'bg-green-500' : 'bg-red-500'
            }`}></div>
            <span className={odooStatus === 'success' ? 'text-green-600' : 'text-red-600'}>
              Odoo {odooStatus === 'success' ? 'Connected' : 'Disconnected'}
            </span>
          </div>
        </div>

        <div className="p-4 border-b border-gray-200">
          <button
            onClick={createNewSession}
            className="w-full bg-blue-500 text-white px-4 py-2 rounded-lg flex items-center justify-center hover:bg-blue-600 transition-colors"
          >
            <Plus size={16} className="mr-2" />
            New Chat
          </button>
        </div>

        {/* Sessions */}
        <div className="flex-1 overflow-y-auto">
          <div className="p-4">
            <h3 className="text-sm font-medium text-gray-500 mb-3">Recent Chats</h3>
            {sessions.map((session) => (
              <div
                key={session.session_id}
                className={`flex items-center justify-between p-3 rounded-lg cursor-pointer mb-2 hover:bg-gray-100 ${
                  currentSession === session.session_id ? 'bg-blue-50 border border-blue-200' : ''
                }`}
                onClick={() => loadSessionMessages(session.session_id)}
              >
                <div className="flex items-center flex-1 min-w-0">
                  <MessageSquare size={16} className="mr-2 text-gray-400" />
                  <span className="text-sm truncate">{session.title}</span>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    deleteSession(session.session_id);
                  }}
                  className="ml-2 text-gray-400 hover:text-red-500"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <div className="bg-white border-b border-gray-200 p-4 flex items-center justify-between">
          <div className="flex items-center">
            <BarChart3 className="mr-2 text-green-500" size={20} />
            <h2 className="text-lg font-semibold">Business Intelligence Chat</h2>
          </div>
          <div className="flex items-center space-x-2 text-sm text-gray-500">
            <TrendingUp size={16} />
            <span>AI-Powered Analytics</span>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full text-center">
              <Bot size={48} className="text-gray-300 mb-4" />
              <h3 className="text-lg font-medium text-gray-600 mb-2">Welcome to Odoo Chatbot!</h3>
              <p className="text-gray-500 mb-6 max-w-md">
                Ask me anything about your business data. I can generate reports, analyze trends, 
                and answer complex business questions using natural language.
              </p>
              
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-w-2xl">
                {getSampleQueries().map((query, index) => (
                  <button
                    key={index}
                    onClick={() => setInput(query)}
                    className="text-left p-3 bg-white border border-gray-200 rounded-lg hover:border-blue-300 hover:bg-blue-50 transition-colors"
                  >
                    <span className="text-sm text-gray-700">{query}</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <>
              {messages.map(renderMessage)}
              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        {/* Input Area */}
        <div className="bg-white border-t border-gray-200 p-4">
          <div className="flex space-x-3">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder="Ask about sales, profits, inventory, or any business data..."
              className="flex-1 border border-gray-300 rounded-lg px-4 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              disabled={loading}
            />
            <button
              onClick={sendMessage}
              disabled={!input.trim() || loading}
              className="bg-blue-500 text-white px-6 py-2 rounded-lg hover:bg-blue-600 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center"
            >
              {loading ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
              ) : (
                <Send size={16} />
              )}
            </button>
          </div>
          
          {odooStatus !== 'success' && (
            <div className="mt-2 text-sm text-amber-600 bg-amber-50 p-2 rounded">
              ⚠️ Odoo connection not configured. Please update your credentials in the backend .env file.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default App;