import os
import json
import uvicorn
import sqlite3
from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig
from apscheduler.schedulers.background import BackgroundScheduler

load_dotenv()

app = FastAPI(title="AQARAT Unified System")
templates = Jinja2Templates(directory="templates")

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# OpenAI & Email Setup
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
conf = ConnectionConfig(
    MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_FROM=os.getenv("MAIL_FROM"),
    MAIL_PORT=587,
    MAIL_SERVER="smtp.gmail.com",
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False
)

# --- Database Setup ---
def init_db():
    conn = sqlite3.connect('appointments.db')
    conn.execute('''CREATE TABLE IF NOT EXISTS appointments 
                    (id INTEGER PRIMARY KEY, name TEXT, email TEXT, phone TEXT, 
                     service TEXT, appt_time TEXT, message TEXT)''')
    conn.commit()
    conn.close()

init_db()

# --- Models ---
class ChatRequest(BaseModel):
    userMessage: str
    chatHistory: list = []

class AppointmentRequest(BaseModel):
    name: str
    email: str
    phone: str
    service: str
    appointment_time: str
    message: str

import json

@app.post("/api/chat")
async def chat(payload: ChatRequest):
    try:
        # Sara data aur instructions system prompt mein
        system_content = """
        You are the Lead Consultant at AQARAT. You speak with wit, sharpness, and luxury.
        
        KNOWLEDGE BASE:
        - PA9 Apartment: $1.4M, Liberty Hill LN. Features: Minimalist, Nordic design, Smart home.
        - K Residence: PKR 85 Lac, Executive Block Lahore. Features: 2-bed townhomes, 2.5-year plan, Gated security.
        - 512 Residential: PKR 4.5 Crore, DHA Phase 6 Lahore. Features: Seismic-proof, Solar grid, High-speed elevators.
        - Vivo Apartment: PKR 2.8 Crore, Gulberg III Lahore. Features: Premium penthouse, Sky lounge, Wellness spa.

        INSTRUCTIONS:
        1. REASONING: When a user mentions a project (e.g., 'Vivo wala', 'Vivo plan'), identify the project from the KNOWLEDGE BASE.
        2. BEHAVIOR: Do not apologize like a bot. If the project isn't in the list, ask sharply for clarification.
        3. TOOLS: 
           - Trigger 'renderProjectsBubble' ONLY if the user asks to "browse", "see all", or "view plans".
           - DO NOT call 'get_project_details' tool. Provide the details directly in your text response using the KNOWLEDGE BASE.
        4. TONE: Persuasive, exclusive, professional. Never use generic phrases like "I have curated these for you".
        """
        
        messages = [{"role": "system", "content": system_content}]
        
        # History Sanitization
        for msg in payload.chatHistory:
            if msg.get("content"):
                messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": payload.userMessage})
        
        # Tools: 'get_project_details' ko hata diya hai kyunki ab AI khud jawab dega
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "renderProjectsBubble",
                    "description": "Trigger only when user asks to see all available premium plans."
                }
            }
        ]
        
        response = client.chat.completions.create(
            model="gpt-5.4-mini",
            messages=messages,
            tools=tools,
            max_completion_tokens=500,
            temperature=0.7 # Low temperature for high precision/reasoning
        )
        
        message = response.choices[0].message
        
        # Handling Tool Call (Sirf renderProjectsBubble ke liye)
        if message.tool_calls:
            func_name = message.tool_calls[0].function.name
            if func_name == "renderProjectsBubble":
                return {
                    "reply": "It is my absolute pleasure to guide you through our most prestigious developments. Here is the collection.", 
                    "action": "renderProjectsBubble"
                }
        
        # Agar koi tool call nahi, toh AI ka text response return karo
        return {"reply": message.content}
        
    except Exception as e:
        print(f"DEBUG ERROR: {e}")
        return {"reply": "Our system is recalibrating. Please contact us at +92 348 1112727."}
# --- Page Routes ---
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.get("/project-detail.html", response_class=HTMLResponse)
async def project_detail(request: Request):
    return templates.TemplateResponse(request=request, name="project-detail.html")

@app.get("/ai-agent.html", response_class=HTMLResponse)
async def ai_agent(request: Request):
    return templates.TemplateResponse(request=request, name="ai-agent.html")
# ISKO THEEK KAREIN:
@app.get("/consult", response_class=HTMLResponse)
async def consult_page(request: Request):
    return templates.TemplateResponse(request=request, name="consult.html")

# --- Booking Route ---

# --- Booking Route ---
@app.post("/book-appointment")
async def book_appointment(data: AppointmentRequest, background_tasks: BackgroundTasks):
    # 1. Database mein save karein
    conn = sqlite3.connect('appointments.db')
    conn.execute("INSERT INTO appointments (name, email, phone, service, appt_time, message) VALUES (?,?,?,?,?,?)",
                 (data.name, data.email, data.phone, data.service, data.appointment_time, data.message))
    conn.commit()
    conn.close()

    client_msg = MessageSchema(
        subject="Booking Confirmed | Your Property Journey Begins",
        recipients=[data.email],
        body=f"""
        <div style="max-width: 600px; margin: auto; font-family: 'Inter', sans-serif; background-color: #F9F9F6; border: 1px solid #eee;">
            <div style="background-color: #1A1917; padding: 40px; text-align: center;">
                <h1 style="color: #D8B676; font-size: 28px; letter-spacing: 5px; margin: 0;">AQARAT</h1>
                <p style="color: #ffffff; font-size: 12px; letter-spacing: 2px; text-transform: uppercase;">Real Estate Excellence</p>
            </div>
            
            <div style="padding: 40px;">
                <h2 style="color: #333; font-family: serif;">Your Appointment is Secure.</h2>
                <p style="color: #666; line-height: 1.6;">Hello <b>{data.name}</b>,<br>Thank you for trusting AQARAT with your property journey. We have received your request for <b>{data.service}</b>.</p>
                
                <div style="background: #ffffff; border: 1px solid #e0e0e0; padding: 20px; margin: 30px 0; border-radius: 8px;">
                    <p style="margin: 0; color: #D8B676; font-weight: bold; font-size: 12px; text-transform: uppercase;">Appointment Details</p>
                    <p style="margin: 5px 0; font-size: 18px; color: #333;">{data.appointment_time}</p>
                </div>

                <p style="color: #666;">Our senior consultant will review your requirements and reach out to you shortly to finalize the details.</p>
            </div>

            <div style="padding: 20px; text-align: center; background: #eee; font-size: 11px; color: #888;">
                <p>Gulberg III, Lahore, Pakistan | +92 348 1112727</p>
                <p>© 2026 AQARAT. All rights reserved.</p>
            </div>
        </div>
        """,
        subtype="html"
    )

    # Owner ke liye Premium Lead Design
    owner_msg = MessageSchema(
        subject="🚀 NEW PROPERTY LEAD: " + data.name,
        recipients=["stemsdreamy@gmail.com"],
        body=f"""
        <div style="max-width: 600px; margin: auto; font-family: sans-serif; border-top: 5px solid #D8B676; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
            <div style="background-color: #1A1917; padding: 20px; text-align: center;">
                <h2 style="color: #D8B676; margin: 0;">AQARAT - Management</h2>
            </div>
            <div style="padding: 30px;">
                <h3 style="color: #333;">New Appointment Request Received</h3>
                <table style="width: 100%; border-collapse: collapse;">
                    <tr style="background-color: #f9f9f6;">
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Client Name</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{data.name}</td>
                    </tr>
                    <tr>
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Service</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{data.service}</td>
                    </tr>
                    <tr style="background-color: #f9f9f6;">
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Phone</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{data.phone}</td>
                    </tr>
                    <tr>
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Preferred Time</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{data.appointment_time}</td>
                    </tr>
                </table>
                <p style="margin-top: 20px;"><b>Message:</b><br>{data.message}</p>
                <br>
                <a href="mailto:{data.email}" style="background-color: #D8B676; color: #000; padding: 12px 20px; text-decoration: none; font-weight: bold; border-radius: 5px;">Reply to Client</a>
            </div>
        </div>
        """,
        subtype="html"
    )
    
    # 4. Dono emails background mein bhej dein
    background_tasks.add_task(FastMail(conf).send_message, client_msg)
    background_tasks.add_task(FastMail(conf).send_message, owner_msg)
    
    return {"status": "success"}
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=5000)