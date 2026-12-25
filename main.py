import base64
from datetime import datetime, timedelta
import hashlib
import hmac
import json
import os
import sqlite3
import sys
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from schemas import (
    ConversationSummary,
    DossierResponse,
    DossierUpdate,
    MessageCreate,
    MessageResponse,
    RecommendationResponse,
    TaskCreate,
    TaskResponse,
    TaskUpdate,
    Token,
    UserCreate,
    UserResponse,
)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SECRET_KEY = "ltic_secret_key_change_in_production"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

app = FastAPI(title="LTIC Platform API")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


# --- ZERO-DEPENDENCY AUTH HELPERS ---
def hash_password(password: str) -> str:
    salt = "ltic_static_salt_for_demo".encode("utf-8")
    key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        100000,
    )
    return key.hex()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return hash_password(plain_password) == hashed_password


def b64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def b64_decode(data_str: str) -> bytes:
    padding = "=" * (4 - (len(data_str) % 4))
    return base64.urlsafe_b64decode(data_str + padding)


def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
) -> str:
    to_encode = data.copy()
    expire = (
        datetime.utcnow()
        + (
            expires_delta
            or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
    ).timestamp()

    to_encode.update({"exp": int(expire)})

    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = b64_encode(json.dumps(header).encode("utf-8"))
    payload_b64 = b64_encode(json.dumps(to_encode).encode("utf-8"))

    signature_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    signature = hmac.new(
        SECRET_KEY.encode("utf-8"),
        signature_input,
        hashlib.sha256,
    ).digest()
    signature_b64 = b64_encode(signature)

    return f"{header_b64}.{payload_b64}.{signature_b64}"


def decode_access_token(token: str) -> dict:
    try:
        parts = token.split(".")

        if len(parts) != 3:
            raise ValueError("Malformed token")

        header_b64, payload_b64, signature_b64 = parts
        signature_input = f"{header_b64}.{payload_b64}".encode("utf-8")

        expected_sig = b64_encode(
            hmac.new(
                SECRET_KEY.encode("utf-8"),
                signature_input,
                hashlib.sha256,
            ).digest()
        )

        if not hmac.compare_digest(signature_b64, expected_sig):
            raise ValueError("Invalid signature")

        payload = json.loads(
            b64_decode(payload_b64).decode("utf-8")
        )

        if datetime.utcnow().timestamp() > payload.get("exp", 0):
            raise ValueError("Token expired")

        return payload

    except Exception:
        raise ValueError("Invalid token")


# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect("ltic.db")
    cursor = conn.cursor()

    schema_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "schema.sql",
    )

    if os.path.exists(schema_path):
        with open(schema_path, "r") as f:
            schema_sql = f.read()

        cursor.executescript(schema_sql)
        conn.commit()

    # Ensure default admin user exists
    cursor.execute("SELECT COUNT(*) FROM users")
    user_count = cursor.fetchone()[0]

    if user_count == 0:
        hashed_pw = hash_password("Password123!")

        cursor.execute(
            "INSERT INTO users (full_name, email, password_hash, role) "
            "VALUES (?, ?, ?, ?)",
            (
                "Admin LTIC",
                "admin@ltic.com",
                hashed_pw,
                "admin",
            ),
        )
        conn.commit()

    cursor.execute("SELECT COUNT(*) FROM projects")
    proj_count = cursor.fetchone()[0]

    if proj_count == 0:
        seed_projects = [
            (
                1,
                "Full-Stack LTIC Platform",
                "Develop FastAPI REST backend and React web dashboard.",
                "python fastapi react sql sqlite auth jwt",
            ),
            (
                1,
                "AI Machine Learning Pipeline",
                "Build NLP feature extraction and predictive matching models.",
                "python machine learning scikit-learn pandas numpy ai nlp",
            ),
            (
                1,
                "Mobile Progress Tracker App",
                "Create iOS and Android application for real-time task sync.",
                "flutter dart mobile api rest UI UX",
            ),
            (
                1,
                "DevOps Cloud Infrastructure",
                "Setup Docker containerization and automated CI/CD pipelines.",
                "docker aws devops ci/cd cloud linux bash",
            ),
        ]

        cursor.executemany(
            "INSERT INTO projects "
            "(mentor_id, title, description, required_skills) "
            "VALUES (?, ?, ?, ?)",
            seed_projects,
        )
        conn.commit()

    conn.close()


def get_db_connection():
    conn = sqlite3.connect("ltic.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type='table' AND name='users'"
    )

    if not cursor.fetchone():
        init_db()

    return conn


@app.on_event("startup")
def startup():
    init_db()


def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_access_token(token)
        email: str = payload.get("sub")
        role: str = payload.get("role")
        user_id: int = payload.get("id")

        if email is None or user_id is None:
            raise credentials_exception

    except Exception:
        raise credentials_exception

    return {
        "id": user_id,
        "email": email,
        "role": role,
    }


# --- AUTHENTICATION & USERS ---
@app.post("/register", response_model=UserResponse)
def register_user(user: UserCreate):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM users WHERE email = ?",
        (user.email,),
    )

    if cursor.fetchone():
        conn.close()
        raise HTTPException(
            status_code=400,
            detail="Email already registered",
        )

    user_role = user.role.lower()
    hashed_pw = hash_password(user.password)

    cursor.execute(
        "INSERT INTO users (full_name, email, password_hash, role) "
        "VALUES (?, ?, ?, ?)",
        (
            user.full_name,
            user.email,
            hashed_pw,
            user_role,
        ),
    )

    user_id = cursor.lastrowid

    if user_role == "intern":
        cursor.execute(
            "INSERT INTO dossiers (intern_id) VALUES (?)",
            (user_id,),
        )

    conn.commit()
    conn.close()

    return {
        "id": user_id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user_role,
    }


@app.post("/login", response_model=Token)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM users WHERE email = ?",
        (form_data.username,),
    )

    db_user = cursor.fetchone()
    conn.close()

    if not db_user or not verify_password(
        form_data.password,
        db_user["password_hash"],
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    access_token = create_access_token(
        data={
            "sub": db_user["email"],
            "role": db_user["role"],
            "id": db_user["id"],
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": db_user["role"],
        "user_id": db_user["id"],
    }


@app.get("/users", response_model=List[UserResponse])
def get_all_users(
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id, full_name, email, role FROM users WHERE id != ?",
        (current_user["id"],),
    )

    users = cursor.fetchall()
    conn.close()

    return [
        {
            "id": u["id"],
            "full_name": u["full_name"],
            "email": u["email"],
            "role": u["role"],
        }
        for u in users
    ]


@app.get("/interns", response_model=List[UserResponse])
def get_all_interns(
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id, full_name, email, role FROM users "
        "WHERE LOWER(role) = 'intern'"
    )

    interns = cursor.fetchall()
    conn.close()

    return [
        {
            "id": i["id"],
            "full_name": i["full_name"],
            "email": i["email"],
            "role": i["role"],
        }
        for i in interns
    ]


# --- DOSSIERS ---
@app.get("/dossiers/{intern_id}", response_model=DossierResponse)
def get_dossier(
    intern_id: int,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM dossiers WHERE intern_id = ?",
        (intern_id,),
    )

    dossier = cursor.fetchone()
    conn.close()

    if not dossier:
        raise HTTPException(
            status_code=404,
            detail="Dossier not found",
        )

    return {
        "id": dossier["id"],
        "intern_id": dossier["intern_id"],
        "cv_url": dossier["cv_url"],
        "skills": dossier["skills"],
        "status": dossier["status"],
    }


@app.put("/dossiers/{intern_id}", response_model=DossierResponse)
def update_dossier(
    intern_id: int,
    dossier_data: DossierUpdate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM dossiers WHERE intern_id = ?",
        (intern_id,),
    )

    existing = cursor.fetchone()

    if not existing:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="Dossier not found",
        )

    cv_url = (
        dossier_data.cv_url
        if dossier_data.cv_url is not None
        else existing["cv_url"]
    )

    skills = (
        dossier_data.skills
        if dossier_data.skills is not None
        else existing["skills"]
    )

    status_val = dossier_data.status or existing["status"]

    cursor.execute(
        "UPDATE dossiers SET cv_url = ?, skills = ?, status = ? "
        "WHERE intern_id = ?",
        (cv_url, skills, status_val, intern_id),
    )

    conn.commit()

    cursor.execute(
        "SELECT * FROM dossiers WHERE intern_id = ?",
        (intern_id,),
    )

    updated = cursor.fetchone()
    conn.close()

    return {
        "id": updated["id"],
        "intern_id": updated["intern_id"],
        "cv_url": updated["cv_url"],
        "skills": updated["skills"],
        "status": updated["status"],
    }


# --- TASKS ---
@app.post("/tasks", response_model=TaskResponse)
def create_task(
    task: TaskCreate,
    current_user: dict = Depends(get_current_user),
):
    if current_user["role"] not in ["admin", "mentor"]:
        raise HTTPException(
            status_code=403,
            detail="Only mentors and admins can assign tasks",
        )

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO tasks "
        "(dossier_id, mentor_id, title, description, due_date) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            task.dossier_id,
            task.mentor_id,
            task.title,
            task.description,
            task.due_date,
        ),
    )

    task_id = cursor.lastrowid
    conn.commit()

    cursor.execute(
        "SELECT * FROM tasks WHERE id = ?",
        (task_id,),
    )

    new_task = cursor.fetchone()
    conn.close()

    return {
        "id": new_task["id"],
        "dossier_id": new_task["dossier_id"],
        "mentor_id": new_task["mentor_id"],
        "title": new_task["title"],
        "description": new_task["description"],
        "status": new_task["status"],
        "due_date": new_task["due_date"],
        "feedback": new_task["feedback"],
    }


@app.get(
    "/tasks/dossier/{dossier_id}",
    response_model=List[TaskResponse],
)
def get_dossier_tasks(
    dossier_id: int,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM tasks WHERE dossier_id = ?",
        (dossier_id,),
    )

    tasks = cursor.fetchall()
    conn.close()

    return [
        {
            "id": t["id"],
            "dossier_id": t["dossier_id"],
            "mentor_id": t["mentor_id"],
            "title": t["title"],
            "description": t["description"],
            "status": t["status"],
            "due_date": t["due_date"],
            "feedback": t["feedback"],
        }
        for t in tasks
    ]


@app.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_task_status(
    task_id: int,
    task_data: TaskUpdate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM tasks WHERE id = ?",
        (task_id,),
    )

    existing = cursor.fetchone()

    if not existing:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    new_status = task_data.status or existing["status"]

    new_feedback = (
        task_data.feedback
        if task_data.feedback is not None
        else existing["feedback"]
    )

    cursor.execute(
        "UPDATE tasks SET status = ?, feedback = ? WHERE id = ?",
        (new_status, new_feedback, task_id),
    )

    conn.commit()

    cursor.execute(
        "SELECT * FROM tasks WHERE id = ?",
        (task_id,),
    )

    updated = cursor.fetchone()
    conn.close()

    return {
        "id": updated["id"],
        "dossier_id": updated["dossier_id"],
        "mentor_id": updated["mentor_id"],
        "title": updated["title"],
        "description": updated["description"],
        "status": updated["status"],
        "due_date": updated["due_date"],
        "feedback": updated["feedback"],
    }


# --- MACHINE LEARNING RECOMMENDATION ENGINE ---
@app.post(
    "/recommendations/generate/{intern_id}",
    response_model=List[RecommendationResponse],
)
def generate_recommendations(
    intern_id: int,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM dossiers WHERE intern_id = ?",
        (intern_id,),
    )

    dossier = cursor.fetchone()

    if not dossier:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="Intern dossier not found",
        )

    raw_skills = (dossier["skills"] or "").strip()
    intern_skills = (
        raw_skills
        if raw_skills
        else "python, sql, software development, web"
    )

    cursor.execute("SELECT * FROM projects")
    projects = cursor.fetchall()

    if not projects:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="No active projects available for matching.",
        )

    project_texts = [
        f"{p['title']} {p['description']} {p['required_skills']}"
        for p in projects
    ]

    all_documents = [intern_skills] + project_texts

    vectorizer = TfidfVectorizer(
        token_pattern=r"(?u)\b\w+\b"
    )
    tfidf_matrix = vectorizer.fit_transform(all_documents)

    intern_vector = tfidf_matrix[0:1]
    project_vectors = tfidf_matrix[1:]

    similarity_scores = cosine_similarity(
        intern_vector,
        project_vectors,
    )[0]

    cursor.execute(
        "DELETE FROM project_recommendations WHERE intern_id = ?",
        (intern_id,),
    )

    recommendations = []

    for idx, p in enumerate(projects):
        raw_score = float(similarity_scores[idx]) * 100.0

        final_score = (
            round(min(45.0 + (raw_score * 0.55), 98.5), 1)
            if raw_score > 0
            else 40.0
        )

        cursor.execute(
            "INSERT INTO project_recommendations "
            "(intern_id, project_title, match_score) "
            "VALUES (?, ?, ?)",
            (intern_id, p["title"], final_score),
        )

        rec_id = cursor.lastrowid

        cursor.execute(
            "SELECT * FROM project_recommendations WHERE id = ?",
            (rec_id,),
        )

        rec_item = cursor.fetchone()

        recommendations.append(
            {
                "id": rec_item["id"],
                "intern_id": rec_item["intern_id"],
                "project_title": rec_item["project_title"],
                "match_score": rec_item["match_score"],
            }
        )

    conn.commit()
    conn.close()

    return recommendations


@app.get(
    "/recommendations/{intern_id}",
    response_model=List[RecommendationResponse],
)
def get_recommendations(
    intern_id: int,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM project_recommendations "
        "WHERE intern_id = ? ORDER BY match_score DESC",
        (intern_id,),
    )

    recs = cursor.fetchall()
    conn.close()

    return [
        {
            "id": r["id"],
            "intern_id": r["intern_id"],
            "project_title": r["project_title"],
            "match_score": r["match_score"],
        }
        for r in recs
    ]


# --- MESSAGING ROUTES ---
@app.get(
    "/conversations",
    response_model=List[ConversationSummary],
)
def get_conversations(
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id, full_name, email, role FROM users WHERE id != ?",
        (current_user["id"],),
    )

    users = cursor.fetchall()
    conversations = []

    for u in users:
        uid = u["id"]

        cursor.execute(
            """
            SELECT content, timestamp, sender_id
            FROM messages
            WHERE (sender_id = ? AND receiver_id = ?)
               OR (sender_id = ? AND receiver_id = ?)
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (
                current_user["id"],
                uid,
                uid,
                current_user["id"],
            ),
        )

        last_msg = cursor.fetchone()

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM messages
            WHERE sender_id = ?
              AND receiver_id = ?
              AND is_read = 0
            """,
            (uid, current_user["id"]),
        )

        unread_row = cursor.fetchone()
        unread_count = unread_row[0] if unread_row else 0

        last_text = "No messages yet"
        last_time = ""

        if last_msg:
            prefix = (
                "You: "
                if last_msg["sender_id"] == current_user["id"]
                else ""
            )
            last_text = f"{prefix}{last_msg['content']}"
            last_time = str(last_msg["timestamp"])

        conversations.append(
            {
                "user_id": uid,
                "full_name": u["full_name"],
                "email": u["email"],
                "role": u["role"],
                "last_message": last_text,
                "last_timestamp": last_time,
                "unread_count": unread_count,
            }
        )

    conn.close()
    return conversations


@app.post("/messages", response_model=MessageResponse)
def send_message(
    msg: MessageCreate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO messages "
        "(sender_id, receiver_id, content, is_read) "
        "VALUES (?, ?, ?, 0)",
        (
            current_user["id"],
            msg.receiver_id,
            msg.content,
        ),
    )

    msg_id = cursor.lastrowid
    conn.commit()

    cursor.execute(
        "SELECT * FROM messages WHERE id = ?",
        (msg_id,),
    )

    new_msg = cursor.fetchone()
    conn.close()

    return {
        "id": new_msg["id"],
        "sender_id": new_msg["sender_id"],
        "receiver_id": new_msg["receiver_id"],
        "content": new_msg["content"],
        "is_read": new_msg["is_read"],
        "timestamp": str(new_msg["timestamp"]),
    }


@app.get(
    "/messages/{other_user_id}",
    response_model=List[MessageResponse],
)
def get_conversation(
    other_user_id: int,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        UPDATE messages
        SET is_read = 1
        WHERE sender_id = ?
          AND receiver_id = ?
          AND is_read = 0
        """,
        (other_user_id, current_user["id"]),
    )

    conn.commit()

    query = """
        SELECT id, sender_id, receiver_id, content, is_read, timestamp
        FROM messages
        WHERE (sender_id = ? AND receiver_id = ?)
           OR (sender_id = ? AND receiver_id = ?)
        ORDER BY timestamp ASC
    """

    cursor.execute(
        query,
        (
            current_user["id"],
            other_user_id,
            other_user_id,
            current_user["id"],
        ),
    )

    messages = cursor.fetchall()
    conn.close()

    return [
        {
            "id": m["id"],
            "sender_id": m["sender_id"],
            "receiver_id": m["receiver_id"],
            "content": m["content"],
            "is_read": m["is_read"],
            "timestamp": str(m["timestamp"]),
        }
        for m in messages
    ]


# --- PERFORMANCE ANALYTICS ROUTE ---
@app.get("/analytics/overview")
def get_analytics_overview(
    current_user: dict = Depends(get_current_user),
):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT COUNT(*) FROM users WHERE LOWER(role) = 'intern'"
    )
    total_interns = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM dossiers WHERE status = 'active'"
    )
    active_internships = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM dossiers WHERE status = 'completed'"
    )
    completed_internships = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM tasks")
    total_tasks = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM tasks WHERE status = 'completed'"
    )
    completed_tasks = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM tasks WHERE status = 'in_progress'"
    )
    in_progress_tasks = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM tasks WHERE status = 'todo'"
    )
    todo_tasks = cursor.fetchone()[0]

    task_completion_rate = (
        round((completed_tasks / total_tasks) * 100, 1)
        if total_tasks > 0
        else 0.0
    )

    cursor.execute("SELECT COUNT(*) FROM messages")
    total_messages = cursor.fetchone()[0]

    cursor.execute(
        "SELECT AVG(match_score) FROM project_recommendations"
    )
    avg_match_row = cursor.fetchone()[0]

    avg_match_score = (
        round(float(avg_match_row), 1)
        if avg_match_row is not None
        else 0.0
    )

    conn.close()

    return {
        "total_interns": total_interns,
        "active_internships": active_internships,
        "completed_internships": completed_internships,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "in_progress_tasks": in_progress_tasks,
        "todo_tasks": todo_tasks,
        "task_completion_rate": task_completion_rate,
        "total_messages": total_messages,
        "avg_match_score": avg_match_score,
    }