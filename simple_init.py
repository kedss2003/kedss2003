#!/usr/bin/env python3
"""
Simple initialization of the Factory Assessment System with sample data
"""

import asyncio
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
import uuid
import hashlib

def simple_hash(password: str) -> str:
    """Simple hash for demo purposes"""
    return hashlib.sha256(password.encode()).hexdigest()

async def init_simple_data():
    """Initialize with simple sample data"""
    
    # Connect to MongoDB
    mongo_url = "mongodb://localhost:27017"
    client = AsyncIOMotorClient(mongo_url)
    db = client["test_database"]
    
    print("🚀 Initializing Factory Assessment System...")
    
    # Clear existing data
    collections = ["users", "zones"]
    for collection in collections:
        await db[collection].delete_many({})
    
    # Create zones
    zones_data = [
        {
            "id": "zone1",
            "name": "Biscuit Production Line A",
            "division": "biscuit",
            "description": "Main biscuit production line",
            "machines": ["Mixer-B1", "Oven-B1"],
            "created_at": datetime.now(timezone.utc)
        },
        {
            "id": "zone2", 
            "name": "PC Assembly Line 1",
            "division": "pc",
            "description": "Primary PC assembly line",
            "machines": ["SMT-Line1", "Wave-Solder"],
            "created_at": datetime.now(timezone.utc)
        }
    ]
    
    await db.zones.insert_many(zones_data)
    print("✅ Created zones")
    
    # Create users with simple hashing
    users_data = [
        {
            "id": "user1",
            "employee_id": "HR001",
            "username": "hr_demo",
            "email": "hr@factory.com",
            "first_name": "Sarah",
            "last_name": "Johnson", 
            "password_hash": simple_hash("password123"),
            "role": "hr",
            "division": "biscuit",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "id": "user2",
            "employee_id": "OP001", 
            "username": "op_demo",
            "email": "op@factory.com",
            "first_name": "James",
            "last_name": "Anderson",
            "password_hash": simple_hash("password123"),
            "role": "operator",
            "division": "biscuit", 
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        },
        {
            "id": "user3",
            "employee_id": "MGR001",
            "username": "manager_demo",
            "email": "mgr@factory.com", 
            "first_name": "Michael",
            "last_name": "Rodriguez",
            "password_hash": simple_hash("password123"),
            "role": "manager",
            "division": "pc",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
    ]
    
    await db.users.insert_many(users_data)
    print("✅ Created users")
    
    print("\\n🎉 Basic data setup complete!")
    print("\\nDemo credentials:")
    print("- HR: hr_demo / password123")
    print("- Operator: op_demo / password123") 
    print("- Manager: manager_demo / password123")
    
    await client.close()

if __name__ == "__main__":
    asyncio.run(init_simple_data())