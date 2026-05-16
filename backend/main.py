# =========================================================
# [1] IMPORT CHUNG
# =========================================================
import os
import uuid
from datetime import datetime
from typing import List, Optional
import json
import re

# FastAPI
from fastapi import FastAPI, HTTPException, Depends, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# =========================================================
# [2] DATABASE CONFIG
# =========================================================

# --- SQL (MySQL - SQLAlchemy Async) ---
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import Column, Integer, String, Text, select

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+aiomysql://root:root_password@db:3306/my_db"
)

engine = create_async_engine(DATABASE_URL, echo=True)

AsyncSessionLocal = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

Base = declarative_base()

# --- MongoDB (Motor) ---
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId

MONGO_URL = os.getenv(
    "MONGO_URL",
    "mongodb://root:example@mongodb:27017"
)

mongo_client = AsyncIOMotorClient(MONGO_URL)
mongo_db = mongo_client["leaf_cpp_database"]
history_collection = mongo_db["analysis_history"]

# --- Neo4j ---
from neo4j import GraphDatabase

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://neo4j:7687")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")

neo4j_driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=("neo4j", NEO4J_PASSWORD)
)

# =========================================================
# [3] AI CONFIG (Gemini)
# =========================================================
from google import genai

API_KEY_GEMINI = "AIzaSyBON9WC35em22DThSpC3HZ5DJPZ7qz0Tt4"

if not API_KEY_GEMINI:
    raise ValueError("Missing Gemini API key")

genai_client = genai.Client(api_key=API_KEY_GEMINI)
MODEL_NAME = "gemini-3-flash-preview"

# =========================================================
# [5] ĐỊNH NGHĨA MODELS & SCHEMAS
# =========================================================

# --- Model MySQL cho Người dùng ---
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100))
    email = Column(String(100), unique=True, index=True)
    role = Column(String(50))
    password = Column(String(100))

# --- API Đổi mật khẩu ---
class PasswordChangeRequest(BaseModel):
    email: str
    old_password: str
    new_password: str

# --- SCHEMAS CHO ADMIN ---
class AdminAddUserRequest(BaseModel):
    name: str
    email: str
    role: str

class AdminUpdateNameRequest(BaseModel):
    email: str
    new_name: str

# --- Login ---
class LoginRequest(BaseModel):
    email: str
    password: str

# --- Analysis Request ---
class AnalysisRequest(BaseModel):
    userEmail: str
    problem_text: str
    problem_input: str
    problem_output: str
    student_code: str

# --- Error Detail ---
class ErrorDetail(BaseModel):
    type: str
    content: str

# --- Analysis Data ---
class AnalysisData(BaseModel):
    topic: str
    problem_type: str
    problem_analysis: List[str]
    diagnostic_errors: List[dict]
    recommendations: List[str]
    sample_code: str
    llm_vs_expert: str

# --- Response ---
class AnalysisResponse(BaseModel):
    status: str
    history_id: Optional[str] = None
    data: AnalysisData

# =================================================================
# --- [6] DEPENDENCIES & STARTUP ---
# =================================================================

app = FastAPI(title="LeafC++ Knowledge Engine")

# Cấu hình CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Lấy session database
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@app.on_event("startup")
async def startup():
    # Tự động tạo bảng MySQL khi khởi động
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

# =================================================================
# --- [7] ENDPOINTS API: HỆ THỐNG NGƯỜI DÙNG (MYSQL) ---
# =================================================================

@app.get("/")
async def root():
    return {"message": "LeafC++ API is running!"}

@app.post("/seed-users")
async def seed_users(db: AsyncSession = Depends(get_db)):
    users_to_seed = [
        {"name": "Nguyễn Tấn Phát", "email": "phat_admin@leaf.com", "role": "Quản trị viên", "password": "123456"},
        {"name": "Nguyễn Tấn Phát", "email": "phat_user@leaf.com", "role": "Người dùng", "password": "123456"},
        {"name": "Trần Gia Huy", "email": "huy_admin@leaf.com", "role": "Quản trị viên", "password": "123456"},
        {"name": "Trần Gia Huy", "email": "huy_user@leaf.com", "role": "Người dùng", "password": "123456"},
        {"name": "Đỗ Minh Khánh Ngân", "email": "ngan_admin@leaf.com", "role": "Quản trị viên", "password": "123456"},
        {"name": "Đỗ Minh Khánh Ngân", "email": "ngan_user@leaf.com", "role": "Người dùng", "password": "123456"},
    ]
    added_count = 0
    for u in users_to_seed:
        result = await db.execute(select(User).filter(User.email == u["email"]))
        if not result.scalars().first():
            db.add(User(**u))
            added_count += 1
    await db.commit()
    return {"message": f"Đã thêm thành công {added_count} tài khoản mới."}

@app.post("/login")
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).filter(User.email == data.email))
    user = result.scalars().first()
    if user and user.password == data.password:
        return {
            "message": "Đăng nhập thành công",
            "user": {"name": user.name, "role": user.role, "email": user.email}
        }
    raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không chính xác")

@app.post("/get-name")
async def get_name(email: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).filter(User.email == email))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    return {"status": "success", "full_name": user.name}

# =================================================================
# --- [8] ENDPOINTS API: PHÂN TÍCH & LỊCH SỬ (AI & MONGO) ---
# =================================================================

# ====== API ======
@app.post("/analyze", response_model=AnalysisResponse)
async def analyze(request: AnalysisRequest):

    prompt = f"""
Bạn là một trợ lý giảng dạy lập trình C++ chuyên nghiệp.

Phân tích bài tập và mã nguồn sau.

Đề bài: {request.problem_text}
Mã nguồn sinh viên: {request.student_code}
Input: {request.problem_input} | Output: {request.problem_output}

YÊU CẦU:
- Trả về JSON hợp lệ (KHÔNG thêm text ngoài JSON)
- Dùng using namespace std;
- Xác định rõ:
    + topic: Chủ đề chính (VD: Mảng, Chuỗi, Đệ quy, DP, Đồ thị...)
    + problem_type: Dạng bài (VD: Tìm max, Đếm, Kiểm tra, Mô phỏng...)
- TẤT CẢ nội dung phải bằng TIẾNG VIỆT, KHÔNG dùng tiếng Anh
- KHÔNG ghi kèm tiếng Anh trong ngoặc

JSON FORMAT:
{{
    "status": "success",
    "data": {{
        "topic": "Tên chủ đề",
        "problem_type": "Dạng bài",

        "problem_analysis": [
            "Phân tích 1",
            "Phân tích 2"
        ],

        "diagnostic_errors": [
            {{"type": "Loại lỗi", "content": "Mô tả"}}
        ],

        "recommendations": [
            "Cách sửa"
        ],

        "sample_code": "Code chuẩn C++",

        "llm_vs_expert": "So sánh"
    }}
}}
"""

    try:
        # ====== CALL GEMINI ======
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt
        )

        content = response.text

        # ====== EXTRACT JSON ======
        json_match = re.search(r'\{.*\}', content, re.DOTALL)

        if not json_match:
            raise ValueError("AI không trả JSON hợp lệ")

        result_json = json.loads(json_match.group())

        # ====== VALIDATE DATA ======
        response_data = result_json.get("data", {})

        response_data.setdefault("topic", "Không xác định")
        response_data.setdefault("problem_type", "Không xác định")
        response_data.setdefault("problem_analysis", [])
        response_data.setdefault("diagnostic_errors", [])
        response_data.setdefault("recommendations", [])
        response_data.setdefault("sample_code", "// N/A")
        response_data.setdefault("llm_vs_expert", "")

        result_json["data"] = response_data

        # ====== SAVE MONGODB ======
        history_id = None
        try:
            history_entry = {
                "user_email": request.userEmail,
                "timestamp": datetime.now(),
                "problem_text": request.problem_text,
                "problem_input": request.problem_input,
                "problem_output": request.problem_output,
                "student_code": request.student_code,
                "analysis_result": response_data
            }

            insert_result = await history_collection.insert_one(history_entry)
            history_id = str(insert_result.inserted_id)

        except Exception as e:
            print("MongoDB error:", e)

        result_json["history_id"] = history_id
        return result_json

    except Exception as e:
        print("SYSTEM ERROR:", str(e))

        return {
            "status": "error",
            "history_id": None,
            "data": {
                "topic": "Lỗi hệ thống",
                "problem_type": "Không xác định",
                "problem_analysis": ["Không thể kết nối AI"],
                "diagnostic_errors": [
                    {"type": "System", "content": str(e)}
                ],
                "recommendations": ["Thử lại sau"],
                "sample_code": "// N/A",
                "llm_vs_expert": "N/A"
            }
        }
    
@app.get("/get-user-history/{email}")
async def get_user_history(email: str):
    try:
        histories = []
        # 1. Thêm "timestamp": 1 vào projection để lấy trường này từ MongoDB
        cursor = history_collection.find(
            {"user_email": email}, 
            {"_id": 1, "problem_text": 1, "timestamp": 1}
        ).sort("timestamp", -1)
        
        async for document in cursor:
            raw_text = document.get("problem_text", "")
            clean_text = raw_text.replace("\n", " ").replace("\r", " ")
            short_text = clean_text[:100] + "..." if len(clean_text) > 100 else clean_text

            # 2. Xử lý định dạng thời gian (ví dụ: HH:MM DD/MM/YYYY)
            ts = document.get("timestamp")
            formatted_time = "N/A"
            if ts:
                # Nếu ts đã là đối tượng datetime (mặc định của Motor/MongoDB)
                formatted_time = ts.strftime("%H:%M %d/%m/%Y")

            histories.append({
                "id": str(document["_id"]),
                "problem_text": short_text,
                "timestamp": formatted_time
            })
            
        return {
            "status": "success", 
            "count": len(histories), 
            "data": histories
        }
    except Exception as e:
        print(f"Lỗi truy xuất lịch sử: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/get-history-detail/{history_id}")
async def get_history_detail(history_id: str):
    try:
        if not ObjectId.is_valid(history_id):
            raise HTTPException(status_code=400, detail="Mã ID không hợp lệ")

        document = await history_collection.find_one({"_id": ObjectId(history_id)})

        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy lịch sử")

        return {
            "status": "success",
            "history_id": str(document["_id"]),
            "topic": document.get("topic", ""),
            "problem_type": document.get("problem_type", ""),
            "problem_text": document.get("problem_text", ""),
            "problem_input": document.get("problem_input", ""),
            "problem_output": document.get("problem_output", ""),
            "student_code": document.get("student_code", ""),
            "data": document.get("analysis_result", {})
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# --- API Đổi mật khẩu ---
@app.post("/change-password")
async def change_password(data: PasswordChangeRequest, db: AsyncSession = Depends(get_db)):
    # 1. Tìm người dùng
    result = await db.execute(select(User).filter(User.email == data.email))
    user = result.scalars().first()
    
    if not user or user.password != data.old_password:
        raise HTTPException(status_code=400, detail="Mật khẩu cũ không chính xác")
    
    # 2. Cập nhật mật khẩu mới
    user.password = data.new_password
    await db.commit()
    return {"status": "success", "message": "Đổi mật khẩu thành công"}

# --- API Xóa lịch sử (Đã có ở yêu cầu trước, nhắc lại để đảm bảo logic) ---
@app.delete("/delete-history/{history_id}")
async def delete_history(history_id: str):
    if not ObjectId.is_valid(history_id):
        raise HTTPException(status_code=400, detail="ID không hợp lệ")
    
    result = await history_collection.delete_one({"_id": ObjectId(history_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")
        
    return {"status": "success", "message": "Xóa thành công"}


# =================================================================
# --- API CHO ADMIN ---
# =================================================================


# --- API 1: Lấy toàn bộ danh sách người dùng ---
@app.get("/admin/users")
async def admin_get_users(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User))
    users = result.scalars().all()
    return [{
        "name": u.name, 
        "email": u.email, 
        "role": u.role
    } for u in users]

# --- API 2: Thêm người dùng mới ---
@app.post("/admin/add-user")
async def admin_add_user(data: AdminAddUserRequest, db: AsyncSession = Depends(get_db)):
    # Kiểm tra email tồn tại
    check = await db.execute(select(User).filter(User.email == data.email))
    if check.scalars().first():
        raise HTTPException(status_code=400, detail="Email này đã tồn tại!")
    
    new_user = User(
        name=data.name,
        email=data.email,
        role=data.role,
        password="123456" # Mật khẩu mặc định
    )
    db.add(new_user)
    await db.commit()
    return {"status": "success", "message": "Đã tạo tài khoản thành công"}

# --- API 3: Cập nhật họ tên ---
@app.put("/admin/update-name")
async def admin_update_name(data: AdminUpdateNameRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).filter(User.email == data.email))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    
    user.name = data.new_name
    await db.commit()
    return {"status": "success"}

# --- API 4: Reset mật khẩu về 123456 ---
@app.post("/admin/reset-password/{email}")
async def admin_reset_password(email: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).filter(User.email == email))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    
    user.password = "123456"
    await db.commit()
    return {"status": "success"}

# --- API 5: Xóa tài khoản ---
@app.delete("/admin/delete-user/{email}")
async def admin_delete_user(email: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).filter(User.email == email))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    
    await db.delete(user)
    await db.commit()
    return {"status": "success"}


# =================================================================
# --- NEO4J---
# =================================================================

# =========================================================
# API: IMPORT KNOWLEDGE GRAPH FROM JSON
# =========================================================
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np

# Khởi tạo model embedding (Hỗ trợ tốt tiếng Việt)
embedder = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
dimension = 384  # Kích thước vector của model MiniLM
# Index FAISS để tìm kiếm nhanh
vector_index = faiss.IndexFlatL2(dimension)
# Biến lưu trữ metadata để ánh xạ từ kết quả vector về ID bài tập trong Neo4j
problem_metadata = []

BATCH_SIZE = 100

def insert_nodes_batch(tx, batch):
    """Sử dụng Cypher thuần túy để gán nhãn động không cần APOC"""
    query = """
    UNWIND $batch AS node
    MERGE (n {id: node.id})
    SET n.name = node.name
    
    // Gán nhãn dựa trên điều kiện logic
    FOREACH (ignoreMe IN CASE WHEN node.label = 'Topic' THEN [1] ELSE [] END | SET n:Topic)
    FOREACH (ignoreMe IN CASE WHEN node.label = 'Problem' THEN [1] ELSE [] END | SET n:Problem)
    FOREACH (ignoreMe IN CASE WHEN node.label = 'Error' THEN [1] ELSE [] END | SET n:Error)
    FOREACH (ignoreMe IN CASE WHEN node.label = 'Solution' THEN [1] ELSE [] END | SET n:Solution)
    FOREACH (ignoreMe IN CASE WHEN node.label = 'ProblemType' THEN [1] ELSE [] END | SET n:ProblemType)
    """
    tx.run(query, batch=batch)

def insert_edges_batch(tx, batch):
    """Sử dụng Cypher thuần túy để tạo quan hệ động không cần APOC"""
    query = """
    UNWIND $batch AS rel
    MATCH (a {id: rel.from})
    MATCH (b {id: rel.to})
    
    // Tạo quan hệ dựa trên trường type
    FOREACH (ignoreMe IN CASE WHEN rel.type = 'BELONGS_TO' THEN [1] ELSE [] END | MERGE (a)-[:BELONGS_TO]->(b))
    FOREACH (ignoreMe IN CASE WHEN rel.type = 'HAS_TYPE' THEN [1] ELSE [] END | MERGE (a)-[:HAS_TYPE]->(b))
    FOREACH (ignoreMe IN CASE WHEN rel.type = 'HAS_ERROR' THEN [1] ELSE [] END | MERGE (a)-[:HAS_ERROR]->(b))
    FOREACH (ignoreMe IN CASE WHEN rel.type = 'FIXED_BY' THEN [1] ELSE [] END | MERGE (a)-[:FIXED_BY]->(b))
    FOREACH (ignoreMe IN CASE WHEN rel.type = 'PART_OF' THEN [1] ELSE [] END | MERGE (a)-[:PART_OF]->(b))
    """
    tx.run(query, batch=batch)

@app.post("/kg/create")
async def create_kg_from_file():
    global problem_metadata, vector_index
    try:
        with open("knowledge.json", "r", encoding="utf-8") as f:
            data = json.load(f)

        nodes = data.get("nodes", [])
        edges = data.get("edges", [])

        with neo4j_driver.session() as session:
            # 1. Xóa dữ liệu cũ trong Neo4j
            session.run("MATCH (n) DETACH DELETE n")

            # 2. Chèn Node & Edge (Dùng bản Cypher thuần đã sửa lỗi APOC)
            for i in range(0, len(nodes), BATCH_SIZE):
                session.execute_write(insert_nodes_batch, nodes[i:i+BATCH_SIZE])
            for i in range(0, len(edges), BATCH_SIZE):
                session.execute_write(insert_edges_batch, edges[i:i+BATCH_SIZE])

        # 3. ĐỒNG BỘ VECTOR - QUAN TRỌNG NHẤT
        problems = [n for n in nodes if n['label'] == 'Problem']
        if problems:
            # Lấy danh sách tên để Encode
            names = [p['name'] for p in problems]
            embeddings = embedder.encode(names)
            
            # Khởi tạo lại Index FAISS mới hoàn toàn
            vector_index = faiss.IndexFlatL2(dimension)
            vector_index.add(np.array(embeddings).astype('float32'))
            
            # Gán lại metadata khớp với thứ tự đã add vào index
            problem_metadata = problems 
            print(f"-> Đã indexed {len(problems)} bài tập vào Vector Store.")

        return {"status": "success", "indexed": len(problems)}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.delete("/kg/clear")
async def clear_neo4j():
    try:
        total_deleted = 0

        with neo4j_driver.session() as session:
            while True:
                result = session.run("""
                    MATCH (n)
                    WITH n LIMIT 2000
                    DETACH DELETE n
                    RETURN COUNT(n) AS deleted
                """)

                deleted = result.single()["deleted"]
                total_deleted += deleted

                if deleted == 0:
                    break

        return {
            "status": "success",
            "deleted_nodes": total_deleted
        }

    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

# =========================================================
# =========================================================
# =========================================================
# =========================================================
# =========================================================
# =========================================================

async def query_neo4j_knowledge_vector(meta: dict):
    # Debug: Kiểm tra xem RAM có dữ liệu không
    print(f"DEBUG: problem_metadata size = {len(problem_metadata)}")
    
    search_query = meta.get("search_query", "")
    if not problem_metadata or not search_query:
        print("WARNING: No metadata or search query found!")
        return []

    # Bước 1: Vector Search
    query_vector = embedder.encode([search_query])
    D, I = vector_index.search(np.array(query_vector).astype('float32'), k=3)
    
    # Bước 2: Lấy ID (Đảm bảo idx hợp lệ)
    similar_problem_ids = []
    for idx in I[0]:
        if 0 <= idx < len(problem_metadata):
            similar_problem_ids.append(problem_metadata[idx]['id'])

    print(f"DEBUG: Found Similar IDs: {similar_problem_ids}")
    
    if not similar_problem_ids:
        return []

    # Bước 3: Truy vấn Neo4j
    query = """
    MATCH (p:Problem)
    WHERE p.id IN $ids
    MATCH (p)-[:BELONGS_TO]->(t:Topic)
    OPTIONAL MATCH (p)-[:HAS_ERROR]->(e:Error)-[:FIXED_BY]->(s:Solution)
    RETURN p.name AS problem, t.name AS topic,
           collect(DISTINCT e.name) AS errors, collect(DISTINCT s.name) AS solutions
    """
    try:
        with neo4j_driver.session() as session:
            result = session.run(query, ids=similar_problem_ids)
            data = [dict(r) for r in result]
            print(f"DEBUG: Graph Results found: {len(data)}")
            return data
    except Exception as e:
        print(f"Neo4j Error: {e}")
        return []

@app.post("/analyze-intelligent", response_model=AnalysisResponse)
async def analyze_intelligent(request: AnalysisRequest):
    try:
        # 1. Trích xuất Metadata (XÓA await ở đây)
        prompt_meta = f"""
        Phân tích bài toán C++ sau: {request.problem_text}
        Yêu cầu trích xuất JSON: 
        {{"topic": "...", "problem_type": "...", "search_query": "Câu tóm tắt mục tiêu bài toán để tìm kiếm vector"}}
        """
        # SỬA: Xóa await
        meta_res = genai_client.models.generate_content(model=MODEL_NAME, contents=prompt_meta)
        
        meta = json.loads(re.search(r"\{.*\}", meta_res.text, re.DOTALL).group())

        # 2. Tìm tri thức liên quan bằng Vector + Graph
        kg_data = await query_neo4j_knowledge_vector(meta)
        context_kg = json.dumps(kg_data, ensure_ascii=False, indent=2)

        # 3. Tổng hợp và Phân tích (LLM #2 - Expert)
        expert_prompt = f"""
        Bạn là chuyên gia lập trình C++. Hãy phân tích bài làm của sinh viên dựa trên tri thức hệ thống.
        
        === TRI THỨC HỆ THỐNG (Expert Knowledge) ===
        {context_kg}

        === BÀI TOÁN CỦA SINH VIÊN ===
        Đề bài: {request.problem_text}
        Code sinh viên: {request.student_code}
        Input: {request.problem_input} | Output: {request.problem_output}

        YÊU CẦU:
        - Trả về JSON tiếng Việt 100%.
        - diagnostic_errors phải là danh sách object [{{"type": "...", "content": "..."}}].
        - sample_code dùng namespace std.

        FORMAT JSON TRẢ VỀ:
        {{
            "topic": "{meta.get('topic')}",
            "problem_type": "{meta.get('problem_type')}",
            "problem_analysis": ["Phân tích 1", "Phân tích 2"],
            "diagnostic_errors": [{{"type": "Logic", "content": "Mô tả lỗi"}}],
            "recommendations": ["Lời khuyên 1"],
            "sample_code": "code...",
            "llm_vs_expert": "So sánh với tri thức chuyên gia..."
        }}
        """

        # --- XEM KẾT QUẢ PROMPT TRƯỚC KHI GỬI ---
        print("\n" + "="*30 + " PROMPT SENT TO AI " + "="*30)
        print(expert_prompt)
        print("="*80 + "\n")

        ai_response = genai_client.models.generate_content(model=MODEL_NAME, contents=expert_prompt)

        # Xử lý JSON từ AI
        clean_text = ai_response.text.strip()
        match = re.search(r"\{.*\}", clean_text, re.DOTALL)
        if not match:
            raise ValueError("AI không trả về JSON hợp lệ")
        
        result_dict = json.loads(match.group())

        # 4. Lưu lịch sử vào MongoDB (Motor Async)
        history_id = None
        analysis_data = result_dict
        try:
            history_entry = {
                "user_email": request.userEmail,
                "timestamp": datetime.now(),
                "problem_text": request.problem_text,
                "student_code": request.student_code,
                "analysis_result": analysis_data
            }
            res = await history_collection.insert_one(history_entry)
            history_id = str(res.inserted_id)
        except Exception as e:
            print(f"Mongo Save Error: {e}")

        # 5. Phản hồi
        return {
            "status": "success",
            "history_id": history_id,
            "data": analysis_data
        }

    except Exception as e:
        print(f"SYSTEM ERROR: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# Startup/Shutdown
@app.on_event("shutdown")
async def shutdown():
    neo4j_driver.close()
    await engine.dispose()

# =================================================================
# --- [9] CHẠY ỨNG DỤNG ---
# =================================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)