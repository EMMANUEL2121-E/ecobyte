from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime, timedelta
import random
import string
import uuid
import jwt
import os

# Initialize the App
app = FastAPI(title="EcoBite Backend with OTP Auth")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
SECRET_KEY = 'your-secret-key-change-in-production'
OTP_VALIDITY = 10  # minutes

# --- OTP STORAGE (In-Memory) ---
otp_storage = {}

# --- DATA MODELS ---

# OTP Models
class SendOTPRequest(BaseModel):
    phone: str

class VerifyOTPRequest(BaseModel):
    otp_id: str
    otp: str

# User Models
class UserBase(BaseModel):
    role: str  # 'owner' or 'customer'

class CustomerRegister(UserBase):
    phone: str
    name: str
    location: str

class ListingCreate(BaseModel):
    item: str
    description: str = "No description"
    originalPrice: float
    discountedPrice: float
    hoursValid: int
    category: str = "General"

class Listing(ListingCreate):
    id: str
    restaurant: str
    expiry: float  # Timestamp
    distance: float = 0.0
    image: str
    status: str = "available"
    claimDetails: dict = None

class ClaimRequest(BaseModel):
    name: str
    phone: str
    time: str

# --- MOCK DATABASE ---
db_listings = []
db_users = []

def init_db():
    """Initialize with sample data"""
    current_time = datetime.now().timestamp() * 1000
    db_listings.append(Listing(
        id="1",
        restaurant="Saffron Spice",
        item="Chicken Hyderabadi Biryani",
        description="Two full portions remaining from lunch service.",
        originalPrice=350.00,
        discountedPrice=175.00,
        hoursValid=2,
        expiry=current_time + (2 * 3600 * 1000),
        image="https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=500&q=60",
        category="Indian"
    ))

init_db()

# --- UTILITY FUNCTIONS ---

def generate_otp():
    """Generate 4-digit OTP"""
    return ''.join(random.choices(string.digits, k=4))

def generate_otp_id():
    """Generate unique OTP ID"""
    return ''.join(random.choices(string.ascii_letters + string.digits, k=16))

def generate_jwt_token(phone: str, role: str, user_id: str):
    """Generate JWT token"""
    payload = {
        'phone': phone,
        'role': role,
        'user_id': user_id,
        'exp': datetime.utcnow() + timedelta(days=30)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')

# --- ROOT ENDPOINT ---

@app.get("/")
def read_root():
    return {
        "message": "Welcome to EcoBite API with OTP Auth",
        "version": "1.0.0"
    }

# --- OTP AUTHENTICATION ENDPOINTS ---

@app.post("/auth/send-otp")
def send_otp(request: SendOTPRequest):
    """Send OTP to phone number"""
    phone = request.phone.strip()
    
    if not phone or len(phone) < 10:
        raise HTTPException(status_code=400, detail="Invalid phone number")
    
    otp = generate_otp()
    otp_id = generate_otp_id()
    expiry = datetime.utcnow() + timedelta(minutes=OTP_VALIDITY)
    
    otp_storage[otp_id] = {
        'otp': otp,
        'phone': phone,
        'expiry': expiry,
        'attempts': 0
    }
    
    print(f"[DEV] OTP for {phone}: {otp}")
    
    return {
        "otp_id": otp_id,
        "message": f"OTP sent to +91{phone}",
        "dev_otp": otp
    }

@app.post("/auth/verify-otp")
def verify_otp(request: VerifyOTPRequest):
    """Verify OTP"""
    otp_id = request.otp_id
    otp_input = request.otp.strip()
    
    if not otp_id or otp_id not in otp_storage:
        raise HTTPException(status_code=400, detail="Invalid OTP ID")
    
    stored = otp_storage[otp_id]
    
    if datetime.utcnow() > stored['expiry']:
        del otp_storage[otp_id]
        raise HTTPException(status_code=400, detail="OTP expired")
    
    if stored['attempts'] >= 3:
        del otp_storage[otp_id]
        raise HTTPException(status_code=400, detail="Too many attempts. Request new OTP")
    
    if otp_input != stored['otp']:
        stored['attempts'] += 1
        raise HTTPException(status_code=400, detail="Incorrect OTP")
    
    phone = stored['phone']
    del otp_storage[otp_id]
    
    # Check if user exists to return full token, else return temp
    user = next((u for u in db_users if u.get('phone') == phone), None)
    
    if user:
         token = generate_jwt_token(phone, user['role'], user['id'])
         return {"message": "Login successful", "auth_token": token, "user": user}
    else:
         # Just return success for verification, frontend handles registration flow
         return {"message": "OTP verified", "phone": phone}

# --- REGISTRATION ENDPOINTS ---

@app.post("/auth/register/customer")
def register_customer(user: CustomerRegister):
    phone = user.phone.strip()
    
    if any(u.get('phone') == phone for u in db_users):
        raise HTTPException(status_code=409, detail="Phone number already registered")
    
    user_id = str(uuid.uuid4())
    user_data = {
        "id": user_id,
        "phone": phone,
        "name": user.name,
        "location": user.location,
        "role": "customer",
        "created_at": datetime.utcnow().isoformat()
    }
    db_users.append(user_data)
    
    auth_token = generate_jwt_token(phone, "customer", user_id)
    
    return {
        "status": "success",
        "message": "Customer registered successfully",
        "user": user_data,
        "auth_token": auth_token
    }

@app.post("/auth/register/owner")
async def register_owner(
    phone: str = Form(...),
    restaurant_name: str = Form(...),
    owner_name: str = Form(...),
    location: str = Form(...),
    fssai: str = Form(...),
):
    """Register restaurant owner"""
    phone = phone.strip()
    
    if any(u.get('phone') == phone for u in db_users):
        raise HTTPException(status_code=409, detail="Phone number already registered")
    
    user_id = str(uuid.uuid4())
    user_data = {
        "id": user_id,
        "phone": phone,
        "restaurant_name": restaurant_name,
        "owner_name": owner_name,
        "location": location,
        "fssai": fssai,
        "role": "owner",
        "created_at": datetime.utcnow().isoformat()
    }
    db_users.append(user_data)
    
    auth_token = generate_jwt_token(phone, "owner", user_id)
    
    return {
        "status": "success",
        "message": "Restaurant registered successfully",
        "user": user_data,
        "auth_token": auth_token
    }

@app.post("/auth/login")
def login(request: SendOTPRequest):
    """Login endpoint - sends OTP to registered user"""
    phone = request.phone.strip()
    
    user = next((u for u in db_users if u.get('phone') == phone), None)
    if not user:
        raise HTTPException(status_code=404, detail="User not found. Please register first.")
    
    return send_otp(request)

# --- LISTING ENDPOINTS ---

@app.get("/listings")
def get_listings():
    return db_listings

@app.post("/listings")
def create_listing(listing: ListingCreate):
    new_id = str(uuid.uuid4())
    current_time = datetime.now().timestamp() * 1000
    
    new_listing = Listing(
        id=new_id,
        restaurant="Spice Garden", # Mock restaurant name
        item=listing.item,
        description=listing.description,
        originalPrice=listing.originalPrice,
        discountedPrice=listing.discountedPrice,
        hoursValid=listing.hoursValid,
        expiry=current_time + (listing.hoursValid * 3600 * 1000),
        image="https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=500&q=60",
        category=listing.category
    )
    
    db_listings.insert(0, new_listing)
    return new_listing

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8081)