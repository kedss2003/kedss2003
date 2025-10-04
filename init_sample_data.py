#!/usr/bin/env python3
"""
Initialize the Factory Assessment System with sample data
"""

import asyncio
import os
import sys
from pathlib import Path
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext
import uuid
import json

# Add the backend directory to the path
sys.path.append(str(Path(__file__).parent / "backend"))

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

async def init_sample_data():
    """Initialize the database with sample data"""
    
    # Connect to MongoDB
    mongo_url = "mongodb://localhost:27017"
    client = AsyncIOMotorClient(mongo_url)
    db = client["test_database"]
    
    print("🚀 Initializing Factory Assessment System with sample data...")
    
    # Clear existing data (optional - comment out if you want to keep existing data)
    collections = ["users", "zones", "video_library", "documents", "assessments", "assessment_responses", "operator_skills"]
    for collection in collections:
        await db[collection].delete_many({})
    print("✅ Cleared existing data")
    
    # Create sample zones
    zones_data = [
        {
            "id": str(uuid.uuid4()),
            "name": "Biscuit Production Line A",
            "division": "biscuit",
            "description": "Main biscuit production line with mixing, baking, and packaging stations",
            "machines": ["Mixer-B1", "Oven-B1", "Cooling-B1", "Packaging-B1"],
            "created_at": datetime.now(timezone.utc)
        },
        {
            "id": str(uuid.uuid4()),
            "name": "Biscuit Quality Control",
            "division": "biscuit",
            "description": "Quality inspection and testing area for biscuit products",
            "machines": ["Weighing-Scale", "Metal-Detector", "Vision-System"],
            "created_at": datetime.now(timezone.utc)
        },
        {
            "id": str(uuid.uuid4()),
            "name": "PC Assembly Line 1",
            "division": "pc",
            "description": "Primary PC assembly line with motherboard and component installation",
            "machines": ["SMT-Line1", "Wave-Solder", "AOI-1", "ICT-1"],
            "created_at": datetime.now(timezone.utc)
        },
        {
            "id": str(uuid.uuid4()),
            "name": "PC Testing Zone",
            "division": "pc",
            "description": "Comprehensive PC testing including burn-in and quality assurance",
            "machines": ["Burn-In-1", "Burn-In-2", "Final-Test", "Packaging-PC1"],
            "created_at": datetime.now(timezone.utc)
        }
    ]
    
    await db.zones.insert_many(zones_data)
    print("✅ Created sample zones")
    
    # Create sample users
    users_data = [
        # HR Users
        {
            "id": str(uuid.uuid4()),
            "employee_id": "HR001",
            "username": "hr_demo",
            "email": "hr@factory.com",
            "first_name": "Sarah",
            "last_name": "Johnson",
            "password_hash": get_password_hash("password123"),
            "role": "hr",
            "division": "biscuit",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        # Managers
        {
            "id": str(uuid.uuid4()),
            "employee_id": "MGR001",
            "username": "manager_biscuit",
            "email": "manager.biscuit@factory.com",
            "first_name": "Michael",
            "last_name": "Rodriguez",
            "password_hash": get_password_hash("password123"),
            "role": "manager",
            "division": "biscuit",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "id": str(uuid.uuid4()),
            "employee_id": "MGR002",
            "username": "manager_pc",
            "email": "manager.pc@factory.com",
            "first_name": "Jennifer",
            "last_name": "Chen",
            "password_hash": get_password_hash("password123"),
            "role": "manager",
            "division": "pc",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        # Supervisors
        {
            "id": str(uuid.uuid4()),
            "employee_id": "SUP001",
            "username": "supervisor_day",
            "email": "supervisor.day@factory.com",
            "first_name": "David",
            "last_name": "Wilson",
            "password_hash": get_password_hash("password123"),
            "role": "supervisor",
            "division": "biscuit",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        # Operators - Biscuit Division
        {
            "id": str(uuid.uuid4()),
            "employee_id": "OP001",
            "username": "op_demo",
            "email": "operator1@factory.com",
            "first_name": "James",
            "last_name": "Anderson",
            "password_hash": get_password_hash("password123"),
            "role": "operator",
            "division": "biscuit",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "id": str(uuid.uuid4()),
            "employee_id": "OP002",
            "username": "mary_baker",
            "email": "mary.baker@factory.com",
            "first_name": "Mary",
            "last_name": "Baker",
            "password_hash": get_password_hash("password123"),
            "role": "operator",
            "division": "biscuit",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        # Operators - PC Division
        {
            "id": str(uuid.uuid4()),
            "employee_id": "OP003",
            "username": "pc_tech1",
            "email": "pc.tech1@factory.com",
            "first_name": "Robert",
            "last_name": "Kim",
            "password_hash": get_password_hash("password123"),
            "role": "operator",
            "division": "pc",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "id": str(uuid.uuid4()),
            "employee_id": "OP004",
            "username": "pc_tech2",
            "email": "pc.tech2@factory.com",
            "first_name": "Lisa",
            "last_name": "Thompson",
            "password_hash": get_password_hash("password123"),
            "role": "operator",
            "division": "pc",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
    ]
    
    await db.users.insert_many(users_data)
    print("✅ Created sample users")
    
    # Create sample assessments with AI-generated questions
    sample_questions = [
        {
            "question": "What is the first step in ensuring safety before operating the mixing equipment?",
            "type": "multiple_choice",
            "options": ["Check temperature", "Wear safety gear", "Start the machine", "Clean the area"],
            "correct_answer": "Wear safety gear",
            "explanation": "Always wear appropriate safety equipment before operating any machinery",
            "category": "safety",
            "difficulty": "basic"
        },
        {
            "question": "What temperature should the oven maintain for optimal biscuit quality?",
            "type": "multiple_choice",
            "options": ["150°C", "180°C", "200°C", "220°C"],
            "correct_answer": "180°C",
            "explanation": "180°C provides the optimal balance for biscuit texture and quality",
            "category": "quality",
            "difficulty": "intermediate"
        },
        {
            "question": "How often should the mixing blades be cleaned during production?",
            "type": "multiple_choice",
            "options": ["Every hour", "Every 2 hours", "Every batch", "End of shift"],
            "correct_answer": "Every batch",
            "explanation": "Cleaning between batches prevents contamination and maintains quality",
            "category": "process",
            "difficulty": "basic"
        },
        {
            "question": "What is the correct procedure if you notice a metal fragment in the product line?",
            "type": "scenario",
            "options": ["Continue production", "Stop line immediately", "Remove fragment only", "Report after shift"],
            "correct_answer": "Stop line immediately",
            "explanation": "Metal contamination requires immediate line stoppage and full investigation",
            "category": "safety",
            "difficulty": "intermediate"
        },
        {
            "question": "The acceptable moisture content for finished biscuits is below what percentage?",
            "type": "multiple_choice",
            "options": ["5%", "3%", "7%", "10%"],
            "correct_answer": "3%",
            "explanation": "Moisture content below 3% ensures proper shelf life and quality",
            "category": "quality",
            "difficulty": "advanced"
        }
    ]
    
    # Create assessments for each zone
    assessments_data = []
    current_week = datetime.now().isocalendar().week
    current_year = datetime.now().year
    
    for zone in zones_data:
        assessment = {
            "id": str(uuid.uuid4()),
            "title": f"Weekly Assessment - {zone['name']} - Week {current_week}",
            "zone_id": zone["id"],
            "division": zone["division"],
            "video_id": None,  # No video initially
            "questions": sample_questions,
            "created_by": next(u["id"] for u in users_data if u["role"] == "hr"),  # HR user
            "week_number": current_week,
            "year": current_year,
            "created_at": datetime.now(timezone.utc)
        }\n        assessments_data.append(assessment)
    
    await db.assessments.insert_many(assessments_data)
    print("✅ Created sample assessments")
    
    # Create sample operator skills data
    operator_skills_data = []
    operators = [u for u in users_data if u["role"] == "operator"]
    
    for operator in operators:
        for zone in zones_data:
            # Only create skills for operators in matching divisions
            if operator["division"] == zone["division"]:
                skills = {
                    "id": str(uuid.uuid4()),
                    "operator_id": operator["id"],
                    "zone_id": zone["id"],
                    "division": zone["division"],
                    "technical_score": 75.0 + (hash(operator["id"] + zone["id"]) % 20),  # Random-ish scores 75-95
                    "safety_score": 80.0 + (hash(operator["employee_id"]) % 15),  # Random-ish scores 80-95
                    "quality_score": 78.0 + (hash(zone["id"]) % 17),  # Random-ish scores 78-95
                    "overall_weighted_score": 0.0,  # Will be calculated
                    "assessment_count": 3,
                    "last_assessment_date": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc)
                }
                
                # Calculate weighted score (50% tech, 25% safety, 25% quality)
                skills["overall_weighted_score"] = (
                    skills["technical_score"] * 0.5 + 
                    skills["safety_score"] * 0.25 + 
                    skills["quality_score"] * 0.25
                )
                
                operator_skills_data.append(skills)
    
    await db.operator_skills.insert_many(operator_skills_data)
    print("✅ Created sample operator skills data")
    
    # Create sample documents
    documents_data = [
        {
            "id": str(uuid.uuid4()),
            "title": "Biscuit Production Safety Manual",
            "file_path": "/uploads/documents/biscuit_safety_manual.pdf",
            "file_type": "manual",
            "division": "biscuit",
            "uploaded_by": next(u["id"] for u in users_data if u["role"] == "hr"),
            "created_at": datetime.now(timezone.utc)
        },
        {
            "id": str(uuid.uuid4()),
            "title": "PC Assembly Quality Procedures",
            "file_path": "/uploads/documents/pc_quality_procedures.pdf",
            "file_type": "procedure",
            "division": "pc",
            "uploaded_by": next(u["id"] for u in users_data if u["role"] == "hr"),
            "created_at": datetime.now(timezone.utc)
        }
    ]
    
    await db.documents.insert_many(documents_data)
    print("✅ Created sample documents")
    
    # Print summary
    print("\\n🎉 Sample data initialization complete!")
    print("\\n👥 Created Users:")
    print("   - HR: hr_demo / password123")
    print("   - Biscuit Manager: manager_biscuit / password123") 
    print("   - PC Manager: manager_pc / password123")
    print("   - Supervisor: supervisor_day / password123")
    print("   - Biscuit Operator: op_demo / password123")
    print("   - PC Operator: pc_tech1 / password123")
    print("\\n🏭 Created Infrastructure:")
    print(f"   - {len(zones_data)} zones across both divisions")
    print(f"   - {len(assessments_data)} weekly assessments")
    print(f"   - {len(operator_skills_data)} operator skill records")
    print(f"   - {len(documents_data)} training documents")
    
    print("\\n🚀 System is ready! You can now:")
    print("   1. Login with any of the demo credentials")
    print("   2. Upload videos to generate AI-powered assessments") 
    print("   3. Take assessments as operators")
    print("   4. View dashboards and analytics")
    print("   5. Track operator performance across zones")
    
    await client.close()

if __name__ == "__main__":
    asyncio.run(init_sample_data())