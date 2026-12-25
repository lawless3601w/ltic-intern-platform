
from typing import List, Optional
from pydantic import BaseModel


# --- USER SCHEMAS ---

class UserCreate(BaseModel):
    full_name: str
    email: str
    password: str
    role: str


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str


class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    user_id: int


# --- DOSSIER SCHEMAS ---

class DossierUpdate(BaseModel):
    cv_url: Optional[str] = None
    skills: Optional[str] = None
    status: Optional[str] = None


class DossierResponse(BaseModel):
    id: int
    intern_id: int
    cv_url: Optional[str] = None
    skills: Optional[str] = None
    status: str


# --- TASK SCHEMAS ---

class TaskCreate(BaseModel):
    dossier_id: int
    mentor_id: int
    title: str
    description: Optional[str] = None
    due_date: Optional[str] = None


class TaskUpdate(BaseModel):
    status: Optional[str] = None
    feedback: Optional[str] = None


class TaskResponse(BaseModel):
    id: int
    dossier_id: int
    mentor_id: int
    title: str
    description: Optional[str] = None
    status: str
    due_date: Optional[str] = None
    feedback: Optional[str] = None


# --- RECOMMENDATION SCHEMAS ---

class RecommendationResponse(BaseModel):
    id: int
    intern_id: int
    project_title: str
    match_score: float


# --- MESSAGING SCHEMAS ---

class MessageCreate(BaseModel):
    receiver_id: int
    content: str


class MessageResponse(BaseModel):
    id: int
    sender_id: int
    receiver_id: int
    content: str
    is_read: int = 0
    timestamp: str


class ConversationSummary(BaseModel):
    user_id: int
    full_name: str
    email: str
    role: str
    last_message: Optional[str] = None
    last_timestamp: Optional[str] = None
    unread_count: int = 0
