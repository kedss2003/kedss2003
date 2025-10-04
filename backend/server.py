from fastapi import FastAPI, APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import hashlib
import shutil
import asyncio
from jose import JWTError, jwt
# from passlib.context import CryptContext
from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContentWithMimeType
import json

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Security
# pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
import hashlib
security = HTTPBearer()

# JWT Configuration
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "your-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# File upload configuration
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)
(UPLOAD_DIR / "videos").mkdir(exist_ok=True)
(UPLOAD_DIR / "documents").mkdir(exist_ok=True)

# Create the main app
app = FastAPI(title="Factory Video Assessment System")
api_router = APIRouter(prefix="/api")

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ========== MODELS ==========

class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    employee_id: str
    username: str
    email: EmailStr
    first_name: str
    last_name: str
    password_hash: str
    role: str  # "operator", "hr", "manager", "supervisor"
    division: str  # "biscuit", "pc"
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    employee_id: str
    username: str
    email: EmailStr
    first_name: str
    last_name: str
    password: str
    role: str
    division: str

class UserLogin(BaseModel):
    username: str  # Can be username or employee_id
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]

class Zone(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    division: str  # "biscuit", "pc"
    description: str
    machines: List[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ZoneCreate(BaseModel):
    name: str
    division: str
    description: str
    machines: List[str] = []

class VideoLibrary(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    zone_id: str
    division: str
    file_path: str
    file_size: int
    duration: Optional[float] = None
    uploaded_by: str  # user_id
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Document(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    file_path: str
    file_type: str  # "manual", "procedure", "guide"
    division: str
    uploaded_by: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Assessment(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    zone_id: str
    division: str
    video_id: Optional[str] = None
    questions: List[Dict[str, Any]] = []
    created_by: str
    week_number: int
    year: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AssessmentResponse(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    assessment_id: str
    operator_id: str
    responses: List[Dict[str, Any]] = []
    scores: Dict[str, float] = {}  # {"safety": 85.0, "quality": 90.0, "process": 88.0}
    total_score: float = 0.0
    weighted_score: float = 0.0  # Based on 50% tech, 25% safety, 25% quality
    completed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class OperatorSkills(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    operator_id: str
    zone_id: str
    division: str
    technical_score: float = 0.0
    safety_score: float = 0.0
    quality_score: float = 0.0
    overall_weighted_score: float = 0.0
    assessment_count: int = 0
    last_assessment_date: Optional[datetime] = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ========== AUTH HELPERS ==========

def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Simple hash verification for demo
    return hashlib.sha256(plain_password.encode()).hexdigest() == hashed_password

def get_password_hash(password: str) -> str:
    # Simple hash for demo
    return hashlib.sha256(password.encode()).hexdigest()

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = await db.users.find_one({"id": user_id})
    if user is None:
        raise credentials_exception
    return User(**user)

def require_role(allowed_roles: List[str]):
    def role_dependency(current_user: User = Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(allowed_roles)}"
            )
        return current_user
    return role_dependency

def require_division_access(user: User, target_division: str) -> bool:
    """Check if user can access target division based on role"""
    if user.role in ["hr", "manager", "supervisor"]:
        return True  # HR, managers, supervisors can access all divisions
    return user.division.lower() == target_division.lower()

# ========== AI HELPERS ==========

async def analyze_video_with_ai(video_path: str, zone_name: str, division: str) -> Dict[str, Any]:
    """Analyze video using Gemini AI to generate assessment questions"""
    try:
        # Initialize Gemini chat
        chat = LlmChat(
            api_key=os.environ["EMERGENT_LLM_KEY"],
            session_id=f"video_analysis_{uuid.uuid4()}",
            system_message="You are an expert factory safety and operations assessor. Analyze videos to create comprehensive assessment questions covering safety, quality, and process parameters."
        ).with_model("gemini", "gemini-2.5-pro")
        
        # Create video file attachment
        video_file = FileContentWithMimeType(
            file_path=video_path,
            mime_type="video/mp4"
        )
        
        # Create analysis prompt
        analysis_prompt = f"""
        Analyze this factory training video from the {zone_name} zone in the {division} division.
        
        Generate 15 assessment questions (5 for each category):
        
        SAFETY QUESTIONS (5 questions):
        - Focus on safety protocols, PPE usage, hazard identification
        - Include scenario-based questions about emergency procedures
        
        QUALITY QUESTIONS (5 questions):
        - Focus on quality control measures, inspection procedures
        - Include questions about defect identification and quality standards
        
        PROCESS QUESTIONS (5 questions):
        - Focus on operational procedures, equipment handling, efficiency
        - Include questions about troubleshooting and best practices
        
        For each question, provide:
        1. Question text
        2. Question type ("multiple_choice", "true_false", "scenario")
        3. Options (if multiple choice)
        4. Correct answer
        5. Explanation
        6. Category ("safety", "quality", "process")
        7. Difficulty level ("basic", "intermediate", "advanced")
        
        Return the response in valid JSON format.
        """
        
        user_message = UserMessage(
            text=analysis_prompt,
            file_contents=[video_file]
        )
        
        response = await chat.send_message(user_message)
        
        # Parse the AI response
        try:
            # Extract JSON from response
            import re
            json_match = re.search(r'```json\n(.*?)\n```', response, re.DOTALL)
            if json_match:
                questions_data = json.loads(json_match.group(1))
            else:
                # Try to parse the entire response as JSON
                questions_data = json.loads(response)
            
            return {
                "success": True,
                "questions": questions_data.get("questions", []),
                "analysis": questions_data.get("analysis", "Video analyzed successfully")
            }
        except json.JSONDecodeError:
            return {
                "success": False,
                "error": "Failed to parse AI response as JSON",
                "raw_response": response
            }
            
    except Exception as e:
        logger.error(f"Video analysis error: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

async def generate_questions_from_documents(document_paths: List[str], zone_name: str, division: str) -> Dict[str, Any]:
    """Generate assessment questions from manual documents"""
    try:
        chat = LlmChat(
            api_key=os.environ["EMERGENT_LLM_KEY"],
            session_id=f"doc_analysis_{uuid.uuid4()}",
            system_message="You are an expert in creating factory training assessments from technical manuals and procedures."
        ).with_model("gemini", "gemini-2.5-pro")
        
        document_content = ""
        for doc_path in document_paths:
            try:
                with open(doc_path, 'r', encoding='utf-8') as f:
                    document_content += f"\n\nDocument: {doc_path}\n{f.read()}\n"
            except Exception as e:
                logger.warning(f"Could not read document {doc_path}: {e}")
        
        prompt = f"""
        Based on these technical documents for the {zone_name} zone in {division} division:
        
        {document_content}
        
        Generate 10 assessment questions covering:
        - Safety protocols and procedures (4 questions)
        - Quality standards and controls (3 questions) 
        - Process operations and troubleshooting (3 questions)
        
        Format as JSON with the same structure as video analysis.
        """
        
        user_message = UserMessage(text=prompt)
        response = await chat.send_message(user_message)
        
        # Parse response similar to video analysis
        try:
            import re
            json_match = re.search(r'```json\n(.*?)\n```', response, re.DOTALL)
            if json_match:
                questions_data = json.loads(json_match.group(1))
            else:
                questions_data = json.loads(response)
            
            return {
                "success": True,
                "questions": questions_data.get("questions", []),
                "analysis": "Document analysis completed successfully"
            }
        except json.JSONDecodeError:
            return {
                "success": False,
                "error": "Failed to parse AI response",
                "raw_response": response
            }
            
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

# ========== API ENDPOINTS ==========

# Auth endpoints
@api_router.post("/auth/register", response_model=Dict[str, str])
async def register_user(user_data: UserCreate, current_user: User = Depends(require_role(["hr", "manager", "supervisor"]))):
    """Register new user (HR/Manager/Supervisor only)"""
    
    # Check if user exists
    existing_user = await db.users.find_one({
        "$or": [
            {"username": user_data.username},
            {"employee_id": user_data.employee_id},
            {"email": user_data.email}
        ]
    })
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this username, employee ID, or email already exists"
        )
    
    # Create user
    user = User(
        employee_id=user_data.employee_id,
        username=user_data.username,
        email=user_data.email,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        password_hash=get_password_hash(user_data.password),
        role=user_data.role,
        division=user_data.division.lower()
    )
    
    await db.users.insert_one(user.dict())
    return {"message": "User created successfully", "user_id": user.id}

@api_router.post("/auth/login", response_model=Token)
async def login(user_credentials: UserLogin):
    """Login with username/employee_id and password"""
    
    # Find user by username or employee_id
    user_doc = await db.users.find_one({
        "$or": [
            {"username": user_credentials.username},
            {"employee_id": user_credentials.username}
        ],
        "is_active": True
    })
    
    if not user_doc or not verify_password(user_credentials.password, user_doc["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )
    
    user = User(**user_doc)
    access_token = create_access_token(data={"sub": user.id})
    
    return Token(
        access_token=access_token,
        user={
            "id": user.id,
            "employee_id": user.employee_id,
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "role": user.role,
            "division": user.division
        }
    )

@api_router.get("/auth/me")
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information"""
    return {
        "id": current_user.id,
        "employee_id": current_user.employee_id,
        "username": current_user.username,
        "email": current_user.email,
        "first_name": current_user.first_name,
        "last_name": current_user.last_name,
        "role": current_user.role,
        "division": current_user.division
    }

# Zone Management
@api_router.post("/zones", response_model=Zone)
async def create_zone(zone_data: ZoneCreate, current_user: User = Depends(require_role(["hr", "manager", "supervisor"]))):
    """Create new zone"""
    zone = Zone(**zone_data.dict())
    await db.zones.insert_one(zone.dict())
    return zone

@api_router.get("/zones", response_model=List[Zone])
async def get_zones(division: Optional[str] = Query(None), current_user: User = Depends(get_current_user)):
    """Get zones with optional division filtering"""
    query = {}
    
    # Apply division filtering based on user role
    if current_user.role == "operator":
        query["division"] = current_user.division
    elif division and require_division_access(current_user, division):
        query["division"] = division.lower()
    
    zones = await db.zones.find(query).to_list(100)
    return [Zone(**zone) for zone in zones]

# Video Library Management
@api_router.post("/videos/upload")
async def upload_video(
    title: str = Form(...),
    zone_id: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(["hr", "manager", "supervisor"]))
):
    """Upload video to library with chunked upload support"""
    
    # Validate file type
    if not file.content_type or not file.content_type.startswith("video/"):
        raise HTTPException(status_code=400, detail="Only video files are allowed")
    
    # Get zone info
    zone = await db.zones.find_one({"id": zone_id})
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    
    # Create unique filename
    file_extension = Path(file.filename).suffix
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = UPLOAD_DIR / "videos" / unique_filename
    
    # Save file with chunked upload
    try:
        with open(file_path, "wb") as buffer:
            while chunk := await file.read(1024 * 1024):  # 1MB chunks
                buffer.write(chunk)
        
        file_size = file_path.stat().st_size
        
        # Create video library entry
        video = VideoLibrary(
            title=title,
            zone_id=zone_id,
            division=zone["division"],
            file_path=str(file_path),
            file_size=file_size,
            uploaded_by=current_user.id
        )
        
        await db.video_library.insert_one(video.dict())
        
        return {
            "message": "Video uploaded successfully",
            "video_id": video.id,
            "file_size": file_size
        }
        
    except Exception as e:
        # Clean up file if database insert fails
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@api_router.get("/videos", response_model=List[VideoLibrary])
async def get_videos(
    division: Optional[str] = Query(None),
    zone_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user)
):
    """Get video library with filtering"""
    query = {}
    
    # Apply role-based filtering
    if current_user.role == "operator":
        query["division"] = current_user.division
    elif division and require_division_access(current_user, division):
        query["division"] = division.lower()
    
    if zone_id:
        query["zone_id"] = zone_id
    
    videos = await db.video_library.find(query).to_list(100)
    return [VideoLibrary(**video) for video in videos]

# Assessment Generation
@api_router.post("/assessments/generate-from-video/{video_id}")
async def generate_assessment_from_video(
    video_id: str,
    current_user: User = Depends(require_role(["hr", "manager", "supervisor"]))
):
    """Generate assessment questions from video using AI"""
    
    # Get video info
    video = await db.video_library.find_one({"id": video_id})
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Get zone info
    zone = await db.zones.find_one({"id": video["zone_id"]})
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    
    # Check division access
    if not require_division_access(current_user, video["division"]):
        raise HTTPException(status_code=403, detail="Access denied to this division")
    
    # Analyze video with AI
    analysis_result = await analyze_video_with_ai(
        video["file_path"], 
        zone["name"], 
        video["division"]
    )
    
    if not analysis_result["success"]:
        raise HTTPException(
            status_code=500, 
            detail=f"Video analysis failed: {analysis_result.get('error', 'Unknown error')}"
        )
    
    # Create assessment
    now = datetime.now(timezone.utc)
    assessment = Assessment(
        title=f"Assessment for {video['title']} - Week {now.isocalendar().week}",
        zone_id=video["zone_id"],
        division=video["division"],
        video_id=video_id,
        questions=analysis_result["questions"],
        created_by=current_user.id,
        week_number=now.isocalendar().week,
        year=now.year
    )
    
    await db.assessments.insert_one(assessment.dict())
    
    return {
        "message": "Assessment generated successfully",
        "assessment_id": assessment.id,
        "questions_count": len(analysis_result["questions"]),
        "analysis": analysis_result.get("analysis", "")
    }

# Assessment Taking
@api_router.get("/assessments", response_model=List[Assessment])
async def get_assessments(
    division: Optional[str] = Query(None),
    zone_id: Optional[str] = Query(None),
    week: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user)
):
    """Get assessments with filtering"""
    query = {}
    
    # Apply role-based filtering
    if current_user.role == "operator":
        query["division"] = current_user.division
    elif division and require_division_access(current_user, division):
        query["division"] = division.lower()
    
    if zone_id:
        query["zone_id"] = zone_id
    if week:
        query["week_number"] = week
        query["year"] = datetime.now().year
    
    assessments = await db.assessments.find(query).to_list(100)
    return [Assessment(**assessment) for assessment in assessments]

@api_router.post("/assessments/{assessment_id}/submit")
async def submit_assessment(
    assessment_id: str,
    responses: List[Dict[str, Any]],
    current_user: User = Depends(require_role(["operator"]))
):
    """Submit assessment responses"""
    
    # Get assessment
    assessment = await db.assessments.find_one({"id": assessment_id})
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")
    
    # Check if operator can access this assessment
    if not require_division_access(current_user, assessment["division"]):
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Calculate scores
    safety_scores = []
    quality_scores = []
    process_scores = []
    
    for i, response in enumerate(responses):
        if i < len(assessment["questions"]):
            question = assessment["questions"][i]
            is_correct = response.get("answer") == question.get("correct_answer")
            score = 100.0 if is_correct else 0.0
            
            category = question.get("category", "process")
            if category == "safety":
                safety_scores.append(score)
            elif category == "quality":
                quality_scores.append(score)
            else:
                process_scores.append(score)
    
    # Calculate category averages
    safety_avg = sum(safety_scores) / len(safety_scores) if safety_scores else 0
    quality_avg = sum(quality_scores) / len(quality_scores) if quality_scores else 0
    process_avg = sum(process_scores) / len(process_scores) if process_scores else 0
    
    # Calculate weighted score (50% tech/process, 25% safety, 25% quality)
    weighted_score = (process_avg * 0.5) + (safety_avg * 0.25) + (quality_avg * 0.25)
    total_score = (safety_avg + quality_avg + process_avg) / 3
    
    # Create assessment response
    assessment_response = AssessmentResponse(
        assessment_id=assessment_id,
        operator_id=current_user.id,
        responses=responses,
        scores={
            "safety": safety_avg,
            "quality": quality_avg,
            "process": process_avg
        },
        total_score=total_score,
        weighted_score=weighted_score
    )
    
    await db.assessment_responses.insert_one(assessment_response.dict())
    
    # Update operator skills
    await update_operator_skills(current_user.id, assessment["zone_id"], assessment["division"], {
        "technical_score": process_avg,
        "safety_score": safety_avg,
        "quality_score": quality_avg,
        "overall_weighted_score": weighted_score
    })
    
    return {
        "message": "Assessment submitted successfully",
        "response_id": assessment_response.id,
        "scores": assessment_response.scores,
        "total_score": total_score,
        "weighted_score": weighted_score
    }

async def update_operator_skills(operator_id: str, zone_id: str, division: str, new_scores: Dict[str, float]):
    """Update operator skills based on assessment results"""
    
    existing_skills = await db.operator_skills.find_one({
        "operator_id": operator_id,
        "zone_id": zone_id
    })
    
    if existing_skills:
        # Calculate running averages
        count = existing_skills["assessment_count"]
        updated_skills = {
            "technical_score": ((existing_skills["technical_score"] * count) + new_scores["technical_score"]) / (count + 1),
            "safety_score": ((existing_skills["safety_score"] * count) + new_scores["safety_score"]) / (count + 1),
            "quality_score": ((existing_skills["quality_score"] * count) + new_scores["quality_score"]) / (count + 1),
            "overall_weighted_score": ((existing_skills["overall_weighted_score"] * count) + new_scores["overall_weighted_score"]) / (count + 1),
            "assessment_count": count + 1,
            "last_assessment_date": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        await db.operator_skills.update_one(
            {"operator_id": operator_id, "zone_id": zone_id},
            {"$set": updated_skills}
        )
    else:
        # Create new skills record
        skills = OperatorSkills(
            operator_id=operator_id,
            zone_id=zone_id,
            division=division,
            technical_score=new_scores["technical_score"],
            safety_score=new_scores["safety_score"],
            quality_score=new_scores["quality_score"],
            overall_weighted_score=new_scores["overall_weighted_score"],
            assessment_count=1,
            last_assessment_date=datetime.now(timezone.utc)
        )
        
        await db.operator_skills.insert_one(skills.dict())

# Dashboard Endpoints
@api_router.get("/dashboard/operator")
async def get_operator_dashboard(current_user: User = Depends(require_role(["operator"]))):
    """Get operator dashboard data"""
    
    # Get operator's recent assessments
    recent_assessments = await db.assessment_responses.find(
        {"operator_id": current_user.id}
    ).sort("completed_at", -1).limit(5).to_list(5)
    
    # Get operator skills across zones
    skills = await db.operator_skills.find(
        {"operator_id": current_user.id}
    ).to_list(10)
    
    # Get available assessments
    available_assessments = await db.assessments.find(
        {"division": current_user.division}
    ).sort("created_at", -1).limit(10).to_list(10)
    
    return {
        "operator_info": {
            "name": f"{current_user.first_name} {current_user.last_name}",
            "employee_id": current_user.employee_id,
            "division": current_user.division
        },
        "recent_scores": recent_assessments,
        "skills_summary": skills,
        "available_assessments": available_assessments
    }

@api_router.get("/dashboard/zone/{zone_id}")
async def get_zone_dashboard(
    zone_id: str,
    current_user: User = Depends(require_role(["manager", "supervisor", "hr"]))
):
    """Get individual zone dashboard"""
    
    # Get zone info
    zone = await db.zones.find_one({"id": zone_id})
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    
    # Check division access
    if not require_division_access(current_user, zone["division"]):
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Get zone performance data
    zone_assessments = await db.assessment_responses.aggregate([
        {
            "$lookup": {
                "from": "assessments",
                "localField": "assessment_id",
                "foreignField": "id",
                "as": "assessment"
            }
        },
        {
            "$match": {
                "assessment.zone_id": zone_id
            }
        },
        {
            "$group": {
                "_id": "$operator_id",
                "avg_weighted_score": {"$avg": "$weighted_score"},
                "assessment_count": {"$sum": 1},
                "latest_assessment": {"$max": "$completed_at"}
            }
        }
    ]).to_list(100)
    
    return {
        "zone_info": zone,
        "performance_data": zone_assessments,
        "total_operators": len(zone_assessments)
    }

@api_router.get("/dashboard/master")
async def get_master_dashboard(
    division: Optional[str] = Query(None),
    current_user: User = Depends(require_role(["hr", "manager", "supervisor"]))
):
    """Get master tracking dashboard for HR"""
    
    # Apply division filtering for managers/supervisors
    division_filter = {}
    if current_user.role in ["manager", "supervisor"] and division:
        if not require_division_access(current_user, division):
            raise HTTPException(status_code=403, detail="Access denied")
        division_filter = {"division": division.lower()}
    elif current_user.role in ["manager", "supervisor"]:
        division_filter = {"division": current_user.division}
    elif division:
        division_filter = {"division": division.lower()}
    
    # Get comprehensive operator skills data
    pipeline = [
        {"$match": division_filter},
        {
            "$lookup": {
                "from": "users",
                "localField": "operator_id",
                "foreignField": "id",
                "as": "operator"
            }
        },
        {
            "$lookup": {
                "from": "zones",
                "localField": "zone_id",
                "foreignField": "id",
                "as": "zone"
            }
        },
        {
            "$unwind": "$operator"
        },
        {
            "$unwind": "$zone"
        },
        {
            "$group": {
                "_id": "$operator_id",
                "operator_info": {"$first": "$operator"},
                "zones": {
                    "$push": {
                        "zone_name": "$zone.name",
                        "technical_score": "$technical_score",
                        "safety_score": "$safety_score",
                        "quality_score": "$quality_score",
                        "overall_weighted_score": "$overall_weighted_score",
                        "assessment_count": "$assessment_count",
                        "last_assessment_date": "$last_assessment_date"
                    }
                },
                "avg_technical": {"$avg": "$technical_score"},
                "avg_safety": {"$avg": "$safety_score"},
                "avg_quality": {"$avg": "$quality_score"},
                "avg_overall": {"$avg": "$overall_weighted_score"}
            }
        },
        {"$sort": {"avg_overall": -1}}
    ]
    
    operator_skills = await db.operator_skills.aggregate(pipeline).to_list(200)
    
    # Get division summary
    division_summary = await db.users.aggregate([
        {"$match": {**division_filter, "role": "operator", "is_active": True}},
        {
            "$group": {
                "_id": "$division",
                "total_operators": {"$sum": 1}
            }
        }
    ]).to_list(10)
    
    return {
        "operator_skills": operator_skills,
        "division_summary": division_summary,
        "total_operators": len(operator_skills)
    }

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

@app.get("/")
async def root():
    return {"message": "Factory Video Assessment System API"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "Factory Assessment API"}