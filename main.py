from fastapi import FastAPI, HTTPException, Response, UploadFile, File, Request
from datetime import datetime, timedelta, timezone
from embeddings import process_pdf,qdrant,COLLECTION_NAME, generate_embedding
from database import get_db_connection
from jose import jwt, JWTError
from fastapi.middleware.cors import CORSMiddleware
from qdrant_client.models import Filter,MatchValue,FieldCondition,SearchParams
import os 
import re 
import hmac
import hashlib
from email_service import send_otp_email, send_password_reset_otp_email
import secrets
import ollama
from schemas import (
    SignupRequest,
    LoginRequest,
    VerifyOTPRequest,
    DatabaseRegisterRequest,
    GrantAccessRequest,
    GrantAccessByEmailRequest,
    AssigRoleRequest,
    AskRequest,
    AskDatabaseRequest,
    AskDatabaseResponse,
    ForgotPasswordRequest,
    VerifyResetOTPRequest,
    ResetPasswordRequest
)
from sql_engine import process_nl2sql

from auth import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    hash_refresh_token
    )
from BM25 import bm25_search
from RRF import reciprocal_rank_fusion
import psycopg2
from psycopg2.extras import RealDictCursor
from encryption import encrypt_password, decrypt_password

# otp = f"{secrets.randbelow(1_000_000):06d}"

# send_otp_email(
#     recipient_email="user@example.com",
#     otp=otp
# )

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")


def get_current_user(request: Request):

    token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Access token missing"
        )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        uid = payload.get("sub")
        role = payload.get("role")
        token_type = payload.get("type")
 
        if not uid or token_type != "access":
            raise HTTPException(
                status_code=401,
                detail="Invalid access token"
            )

        return {
            "uid": int(uid),
            "role": role
        }

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token"
        )

app = FastAPI(
    title="Document RAG API",
    description="Authentication and document access API",
    version="1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {
        "message": "Document RAG API is running"
    }

@app.get("/auth/me")
def get_my_session(request: Request):
    current_user = get_current_user(request)
    conn = get_db_connection()
    email = None
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT email FROM users WHERE uid = %s", (current_user["uid"],))
            row = cur.fetchone()
            if row:
                email = row[0]
    finally:
        conn.close()

    return {
        "authenticated": True,
        "uid": current_user["uid"],
        "role": current_user["role"],
        "email": email
    }


@app.post("/auth/logout")
def logout(request: Request, response: Response):
    refresh_token = request.cookies.get("refresh_token")
    if refresh_token:
        try:
            token_hash = hash_refresh_token(refresh_token)
            conn = get_db_connection()
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE refresh_tokens SET revoked = TRUE WHERE token_hash = %s",
                    (token_hash,)
                )
                conn.commit()
            conn.close()
        except Exception as e:
            print("[LOGOUT] Token revocation warning:", e)

    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/")
    response.set_cookie(key="access_token", value="", max_age=0, expires=0, path="/", httponly=True, samesite="lax")
    response.set_cookie(key="refresh_token", value="", max_age=0, expires=0, path="/", httponly=True, samesite="lax")

    return {"message": "Logged out successfully"}



# @app.post("/setup-roles")
# def setup_roles():

#     conn = get_db_connection()
#     cursor = conn.cursor()

#     try:

#         cursor.execute(
#             "SELECT role_id FROM roles WHERE role_name = %s",
#             ("admin",)
#         )

#         admin_role = cursor.fetchone()

#         if not admin_role:
#             cursor.execute(
#                 "INSERT INTO roles (role_name) VALUES (%s)",
#                 ("admin",)
#             )

#         cursor.execute(
#             "SELECT role_id FROM roles WHERE role_name = %s",
#             ("user",)
#         )

#         user_role = cursor.fetchone()

#         if not user_role:
#             cursor.execute(
#                 "INSERT INTO roles (role_name) VALUES (%s)",
#                 ("user",)
#             )

#         conn.commit()

#         return {
#             "message": "Roles created successfully"
#         }

#     except Exception as e:

#         conn.rollback()

#         raise HTTPException(
#             status_code=500,
#             detail=str(e)
#         )

#     finally:

#         cursor.close()
#         conn.close()


@app.post("/auth/signup")
def signup(data: SignupRequest):

    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        cursor.execute(
            "SELECT uid FROM users WHERE email = %s",
            (data.email,)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            raise HTTPException(
                status_code=400,
                detail="Email already registered"
            )
        
        allowed_roles = [
            "data_analyst",
            "python_dev",
            "business_analyst"
        ]

        if data.role not in allowed_roles:
            raise HTTPException(
                status_code=400,
                detail="Invalid role. Choose dataanalyst, python_dev, or business_analyst."
            )

        cursor.execute(
            """
            SELECT role_id
            FROM roles
            WHERE role_name = %s
            """,
            (data.role,)
        )

        role = cursor.fetchone()

        if not role:
            raise HTTPException(
                status_code=500,
                detail="Selected role does not exist in database."
            )

        role_id = role[0]

        hashed_password = hash_password(data.password)

        cursor.execute(
            """
            INSERT INTO users
            (role_id, email, password)
            VALUES (%s, %s, %s)
            RETURNING uid
            """,
            (
                role_id,
                data.email,
                hashed_password
            )
        )

        uid = cursor.fetchone()[0]

        conn.commit()

        return {
            "message": "User registered successfully",
            "uid": uid,
            "email": data.email,
            "role": data.role
        }

    except HTTPException:

        conn.rollback()
        raise

    except Exception as e:

        conn.rollback()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:

        cursor.close()
        conn.close()

@app.post("/auth/login")
def login(data: LoginRequest):

    conn = get_db_connection()
    cursor = conn.cursor()

    email = data.email.strip()

    try:
        cursor.execute(
            """
            SELECT uid, password
            FROM users
            WHERE email = %s
            """,
            (email,)
        )

        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        uid = user[0]
        stored_password = user[1]

        if not verify_password(data.password, stored_password):
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        otp = f"{secrets.randbelow(1_000_000):06d}"

        otp_hash = hashlib.sha256(
            otp.encode("utf-8")
        ).hexdigest()

        cursor.execute(
            """
            INSERT INTO login_otps
                (email, otp_hash, expires_at, attempts, created_at)
            VALUES
                (%s, %s, %s, 0, %s)
            ON CONFLICT (email)
            DO UPDATE SET
                otp_hash = EXCLUDED.otp_hash,
                expires_at = EXCLUDED.expires_at,
                attempts = 0,
                created_at = EXCLUDED.created_at
            """,
            (
                email,
                otp_hash,
                datetime.now(timezone.utc) + timedelta(minutes=5),
                datetime.now(timezone.utc)
            )
        )

        conn.commit()

        try:
            send_otp_email(email, otp)

        except Exception:
            cursor.execute(
                "DELETE FROM login_otps WHERE email = %s",
                (email,)
            )
            conn.commit()

            raise HTTPException(
                status_code=500,
                detail="Unable to send OTP. Please try again."
            )

        return {
            "message": "OTP sent to your registered email.",
            "otp_required": True
        }

    except HTTPException:
        raise

    except Exception:
        conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to process login."
        )

    finally:
        cursor.close()
        conn.close()

@app.post("/auth/verify-otp")
def verify_login_otp(
    data: VerifyOTPRequest,
    response: Response
):
    conn = get_db_connection()
    cursor = conn.cursor()

    email = str(data.email).strip()

    try:
        cursor.execute(
            """
            SELECT otp_hash, expires_at, attempts
            FROM login_otps
            WHERE email = %s
            """,
            (email,)
        )

        pending_otp = cursor.fetchone()

        if not pending_otp:
            raise HTTPException(
                status_code=400,
                detail="No pending OTP found. Please sign in again."
            )

        stored_hash, expires_at, attempts = pending_otp

        if attempts >= 5:
            cursor.execute(
                "DELETE FROM login_otps WHERE email = %s",
                (email,)
            )
            conn.commit()

            raise HTTPException(
                status_code=429,
                detail="Too many incorrect attempts. Please sign in again."
            )

        if datetime.now(timezone.utc) >= expires_at:
            cursor.execute(
                "DELETE FROM login_otps WHERE email = %s",
                (email,)
            )
            conn.commit()

            raise HTTPException(
                status_code=400,
                detail="OTP expired. Please sign in again."
            )

        submitted_hash = hashlib.sha256(
            data.otp.encode("utf-8")
        ).hexdigest()

        if not hmac.compare_digest(submitted_hash, stored_hash):
            cursor.execute(
                """
                UPDATE login_otps
                SET attempts = attempts + 1
                WHERE email = %s
                """,
                (email,)
            )
            conn.commit()

            raise HTTPException(
                status_code=400,
                detail="Incorrect OTP."
            )

        cursor.execute(
            """
            SELECT u.uid, r.role_name
            FROM users u
            JOIN roles r ON u.role_id = r.role_id
            WHERE u.email = %s
            """,
            (email,)
        )

        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=401,
                detail="User account not found."
            )

        uid = user[0]
        role_name = user[1]

        access_token = create_access_token(
            uid=uid,
            role=role_name
        )

        refresh_token = create_refresh_token(uid=uid)

        token_hash = hash_refresh_token(refresh_token)

        cursor.execute(
            """
            INSERT INTO refresh_tokens
                (uid, token_hash, expires_at)
            VALUES (%s, %s, %s)
            """,
            (
                uid,
                token_hash,
                datetime.now(timezone.utc) + timedelta(days=7)
            )
        )

        cursor.execute(
            "DELETE FROM login_otps WHERE email = %s",
            (email,)
        )

        conn.commit()

        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,
            secure=False,
            samesite="lax",
            max_age=30 * 60,
            path="/"
        )

        response.set_cookie(
            key="refresh_token",
            value=refresh_token,
            httponly=True,
            secure=False,
            samesite="lax",
            max_age=7 * 24 * 60 * 60,
            path="/"
        )

        return {
            "message": "Login successful.",
            "uid": uid,
            "role": role_name
        }

    except HTTPException:
        raise

    except Exception:
        conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to verify OTP."
        )

    finally:
        cursor.close()
        conn.close()


def ensure_password_reset_table():
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS password_reset_otps (
                    email VARCHAR PRIMARY KEY,
                    otp_hash VARCHAR NOT NULL,
                    reset_token VARCHAR,
                    expires_at TIMESTAMPTZ NOT NULL,
                    attempts INT DEFAULT 0,
                    created_at TIMESTAMPTZ NOT NULL
                );
            """)
            conn.commit()
        conn.close()
    except Exception as e:
        print("[DB WARNING] Failed to ensure password_reset_otps table:", e)

ensure_password_reset_table()


@app.post("/auth/forgot-password/request-otp")
def request_password_reset_otp(data: ForgotPasswordRequest):
    email = data.email.strip().lower()

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT u.uid, r.role_name
            FROM users u
            JOIN roles r ON u.role_id = r.role_id
            WHERE LOWER(u.email) = %s
            """,
            (email,)
        )
        user = cursor.fetchone()

        if not user or user[1].lower() == "admin":
            return {
                "message": "If your email is registered as an eligible user account, a password reset OTP has been sent."
            }

        cursor.execute(
            """
            SELECT created_at
            FROM password_reset_otps
            WHERE email = %s
            """,
            (email,)
        )
        existing_req = cursor.fetchone()
        if existing_req and existing_req[0]:
            last_created = existing_req[0]
            if datetime.now(timezone.utc) - last_created < timedelta(seconds=60):
                raise HTTPException(
                    status_code=429,
                    detail="Please wait at least 60 seconds before requesting another password reset OTP."
                )

        otp = f"{secrets.randbelow(1_000_000):06d}"
        otp_hash = hashlib.sha256(otp.encode("utf-8")).hexdigest()
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
        now_utc = datetime.now(timezone.utc)

        cursor.execute(
            """
            INSERT INTO password_reset_otps
                (email, otp_hash, reset_token, expires_at, attempts, created_at)
            VALUES
                (%s, %s, NULL, %s, 0, %s)
            ON CONFLICT (email)
            DO UPDATE SET
                otp_hash = EXCLUDED.otp_hash,
                reset_token = NULL,
                expires_at = EXCLUDED.expires_at,
                attempts = 0,
                created_at = EXCLUDED.created_at
            """,
            (email, otp_hash, expires_at, now_utc)
        )
        conn.commit()

        try:
            send_password_reset_otp_email(email, otp)
        except Exception as e:
            cursor.execute("DELETE FROM password_reset_otps WHERE email = %s", (email,))
            conn.commit()
            print("[RESET OTP EMAIL ERROR]:", e)
            raise HTTPException(
                status_code=500,
                detail="Unable to send OTP email. Please verify SMTP settings and try again."
            )

        return {
            "message": "If your email is registered as an eligible user account, a password reset OTP has been sent."
        }

    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        print("[FORGOT PASSWORD ERROR]:", e)
        raise HTTPException(
            status_code=500,
            detail="Unable to process password reset request."
        )
    finally:
        cursor.close()
        conn.close()


@app.post("/auth/forgot-password/verify-otp")
def verify_password_reset_otp(data: VerifyResetOTPRequest):
    email = data.email.strip().lower()
    submitted_otp = data.otp.strip()

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT otp_hash, expires_at, attempts
            FROM password_reset_otps
            WHERE email = %s
            """,
            (email,)
        )
        record = cursor.fetchone()

        if not record or not record[0]:
            raise HTTPException(
                status_code=400,
                detail="No active password reset request found. Please request a new OTP."
            )

        stored_otp_hash, expires_at, attempts = record

        if attempts >= 5:
            cursor.execute("DELETE FROM password_reset_otps WHERE email = %s", (email,))
            conn.commit()
            raise HTTPException(
                status_code=429,
                detail="Maximum incorrect OTP attempts exceeded. Please request a new OTP."
            )

        if datetime.now(timezone.utc) >= expires_at:
            cursor.execute("DELETE FROM password_reset_otps WHERE email = %s", (email,))
            conn.commit()
            raise HTTPException(
                status_code=400,
                detail="OTP has expired. Please request a new OTP."
            )

        submitted_hash = hashlib.sha256(submitted_otp.encode("utf-8")).hexdigest()

        if not hmac.compare_digest(submitted_hash, stored_otp_hash):
            cursor.execute(
                """
                UPDATE password_reset_otps
                SET attempts = attempts + 1
                WHERE email = %s
                """,
                (email,)
            )
            conn.commit()
            remaining_attempts = max(0, 4 - attempts)
            raise HTTPException(
                status_code=400,
                detail=f"Incorrect OTP. {remaining_attempts} attempts remaining."
            )

        reset_token = secrets.token_urlsafe(32)
        token_expires = datetime.now(timezone.utc) + timedelta(minutes=5)

        cursor.execute(
            """
            UPDATE password_reset_otps
            SET reset_token = %s,
                otp_hash = '',
                expires_at = %s,
                attempts = 0
            WHERE email = %s
            """,
            (reset_token, token_expires, email)
        )
        conn.commit()

        return {
            "message": "OTP verified successfully. You may now enter your new password.",
            "reset_token": reset_token
        }

    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        print("[VERIFY RESET OTP ERROR]:", e)
        raise HTTPException(
            status_code=500,
            detail="Unable to verify password reset OTP."
        )
    finally:
        cursor.close()
        conn.close()


@app.post("/auth/forgot-password/reset-password")
def reset_password(data: ResetPasswordRequest):
    email = data.email.strip().lower()

    if data.new_password != data.confirm_password:
        raise HTTPException(
            status_code=400,
            detail="New password and confirm password do not match."
        )

    if len(data.new_password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 6 characters long."
        )

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT reset_token, expires_at
            FROM password_reset_otps
            WHERE email = %s
            """,
            (email,)
        )
        record = cursor.fetchone()

        if not record or not record[0]:
            raise HTTPException(
                status_code=400,
                detail="No verified password reset session found. Please request a new OTP."
            )

        stored_token, expires_at = record

        if datetime.now(timezone.utc) >= expires_at:
            cursor.execute("DELETE FROM password_reset_otps WHERE email = %s", (email,))
            conn.commit()
            raise HTTPException(
                status_code=400,
                detail="Password reset session has expired. Please request a new OTP."
            )

        if not hmac.compare_digest(data.reset_token, stored_token):
            raise HTTPException(
                status_code=400,
                detail="Invalid password reset token. Please request a new OTP."
            )

        cursor.execute(
            """
            SELECT u.uid, r.role_name
            FROM users u
            JOIN roles r ON u.role_id = r.role_id
            WHERE LOWER(u.email) = %s
            """,
            (email,)
        )
        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=404,
                detail="User account not found."
            )

        uid, role_name = user

        if role_name.lower() == "admin":
            cursor.execute("DELETE FROM password_reset_otps WHERE email = %s", (email,))
            conn.commit()
            raise HTTPException(
                status_code=403,
                detail="Admin password cannot be reset via this flow."
            )

        new_hashed_password = hash_password(data.new_password)

        cursor.execute(
            """
            UPDATE users
            SET password = %s
            WHERE uid = %s
            """,
            (new_hashed_password, uid)
        )

        cursor.execute("DELETE FROM password_reset_otps WHERE email = %s", (email,))

        cursor.execute("UPDATE refresh_tokens SET revoked = TRUE WHERE uid = %s", (uid,))

        conn.commit()

        return {
            "message": "Password reset successfully. You can now log in with your new password."
        }

    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        print("[RESET PASSWORD ERROR]:", e)
        raise HTTPException(
            status_code=500,
            detail="Unable to reset password."
        )
    finally:
        cursor.close()
        conn.close()


@app.put("/admin/assign-role")
def assign_user_role(
    data: AssigRoleRequest,
    request: Request
):
    current_user = get_current_user(request)

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only administrators can assign roles."
        )

    allowed_roles = {
        "data_analyst",
        "python_dev",
        "business_analyst"
    }

    if data.role not in allowed_roles:
        raise HTTPException(
            status_code=400,
            detail="Invalid role."
        )

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT role_id
            FROM roles
            WHERE role_name = %s
            """,
            (data.role,)
        )

        role = cursor.fetchone()

        if not role:
            raise HTTPException(
                status_code=404,
                detail="Role does not exist in the database."
            )

        role_id = role[0]

        cursor.execute(
            """
            UPDATE users
            SET role_id = %s
            WHERE uid = %s
            RETURNING uid, email
            """,
            (role_id, data.uid)
        )

        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=404,
                detail="User not found."
            )

        conn.commit()

        return {
            "message": "User role updated successfully.",
            "uid": user[0],
            "email": user[1],
            "role": data.role
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to assign user role."
        )

    finally:
        cursor.close()
        conn.close()


@app.post("/admin/create-user")
def admin_create_user(
    data: SignupRequest,
    request: Request
):
    current_user = get_current_user(request)
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        email = str(data.email).strip().lower()
        cursor.execute("SELECT uid FROM users WHERE LOWER(email) = %s", (email,))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Email already registered")

        cursor.execute("SELECT role_id FROM roles WHERE role_name = %s", (data.role,))
        role_row = cursor.fetchone()
        if not role_row:
            raise HTTPException(status_code=400, detail=f"Invalid role: {data.role}")

        role_id = role_row[0]
        hashed_password = hash_password(data.password)

        cursor.execute(
            """
            INSERT INTO users (role_id, email, password)
            VALUES (%s, %s, %s)
            RETURNING uid
            """,
            (role_id, email, hashed_password)
        )
        new_uid = cursor.fetchone()[0]

        cursor.execute("SELECT database_id FROM registered_databases WHERE is_active = TRUE")
        active_dbs = cursor.fetchall()
        for db in active_dbs:
            cursor.execute(
                """
                INSERT INTO database_user_access (database_id, uid, granted_by)
                VALUES (%s, %s, %s)
                ON CONFLICT (database_id, uid) DO NOTHING
                """,
                (db[0], new_uid, current_user["uid"])
            )

        conn.commit()

        return {
            "message": "User created successfully.",
            "uid": new_uid,
            "email": email,
            "role": data.role
        }

    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()


@app.get("/admin/documents")
def get_admin_documents(request: Request):
    current_user = get_current_user(request)
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT d.pdf_id, d.filename, d.uploaded_by, d.uploaded_at, u.email as uploader_email
                FROM documents d
                LEFT JOIN users u ON u.uid = d.uploaded_by
                ORDER BY d.uploaded_at DESC
                """
            )
            docs = cur.fetchall()

        return {
            "documents": [
                {
                    "pdf_id": d["pdf_id"],
                    "filename": d["filename"],
                    "uploaded_by": d["uploaded_by"],
                    "uploader_email": d.get("uploader_email") or f"User #{d['uploaded_by']}",
                    "uploaded_at": d["uploaded_at"].isoformat() if d["uploaded_at"] else None
                }
                for d in docs
            ]
        }
    finally:
        conn.close()


@app.post("/admin/grant-access")
def grant_document_access(
    data: GrantAccessByEmailRequest,
    request: Request
):
    current_user = get_current_user(request)
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        email = str(data.email).strip().lower()

        cursor.execute("SELECT uid, email FROM users WHERE LOWER(email) = %s", (email,))
        user_row = cursor.fetchone()
        if not user_row:
            raise HTTPException(status_code=404, detail=f"User with email '{email}' does not exist.")

        target_uid = user_row[0]

        cursor.execute("SELECT pdf_id, filename FROM documents WHERE pdf_id = %s", (data.pdf_id,))
        doc_row = cursor.fetchone()
        if not doc_row:
            raise HTTPException(status_code=404, detail="Selected PDF document does not exist.")

        pdf_filename = doc_row[1]

        cursor.execute(
            "SELECT access_id FROM user_access WHERE pdf_id = %s AND uid = %s",
            (data.pdf_id, target_uid)
        )
        existing_access = cursor.fetchone()
        if existing_access:
            return {
                "message": f"User '{email}' already has access to '{pdf_filename}'.",
                "access_id": existing_access[0],
                "already_granted": True
            }

        cursor.execute(
            """
            INSERT INTO user_access (pdf_id, uid, granted_by, granted_at)
            VALUES (%s, %s, %s, NOW())
            RETURNING access_id
            """,
            (data.pdf_id, target_uid, current_user["uid"])
        )
        access_id = cursor.fetchone()[0]
        conn.commit()

        return {
            "message": f"Access to '{pdf_filename}' granted to '{email}' successfully.",
            "access_id": access_id,
            "pdf_id": data.pdf_id,
            "uid": target_uid
        }

    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()


@app.get("/documents/accessible")
def get_accessible_documents(request: Request):
    current_user = get_current_user(request)
    uid = current_user["uid"]
    role = str(current_user.get("role", "")).strip().lower()

    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if role == "admin":
                cur.execute(
                    """
                    SELECT d.pdf_id, d.filename, d.uploaded_by, d.uploaded_at,
                           'admin' AS access_type
                    FROM documents d
                    ORDER BY d.uploaded_at DESC
                    """
                )
            else:
                cur.execute(
                    """
                    SELECT DISTINCT d.pdf_id, d.filename, d.uploaded_by, d.uploaded_at,
                           CASE WHEN d.uploaded_by = %s THEN 'owner' ELSE 'granted' END AS access_type
                    FROM documents d
                    LEFT JOIN user_access ua
                        ON ua.pdf_id = d.pdf_id AND ua.uid = %s
                    WHERE d.uploaded_by = %s OR ua.uid IS NOT NULL
                    ORDER BY d.uploaded_at DESC
                    """,
                    (uid, uid, uid)
                )

            docs = cur.fetchall()

        return {
            "documents": [
                {
                    "pdf_id": d["pdf_id"],
                    "filename": d["filename"],
                    "uploaded_by": d["uploaded_by"],
                    "access_type": d.get("access_type", "owner"),
                    "uploaded_at": d["uploaded_at"].isoformat() if d["uploaded_at"] else None
                }
                for d in docs
            ]
        }
    finally:
        conn.close()


@app.post("/upload")
def upload_pdf(

    request: Request,
    files: list[UploadFile] = File(...)
):

    current_user = get_current_user(request)

    uid = current_user["uid"]

    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        cursor.execute(
            """
            SELECT role_id
            FROM users
            WHERE uid = %s
            """,
            (uid,)
        )

        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=404,
                detail="User not found"
            )

        role_id = user[0]
        upload_folder = "Documents"
        os.makedirs(upload_folder, exist_ok=True)

        uploaded_files = []

        for file in files:
            if not file.filename.lower().endswith(".pdf"):
                raise HTTPException(
                    status_code=400,
                    detail=f"{file.filename} is not a PDF"
                )

            cursor.execute(
                """
                INSERT INTO documents
                (filename, pdf_path, uploaded_by, role_id)
                VALUES (%s, %s, %s, %s)
                RETURNING pdf_id
                """,
                (
                    file.filename,
                    "pending",
                    uid,
                    role_id
                )
            )

            pdf_id = cursor.fetchone()[0]

            pdf_path = os.path.join(
                upload_folder,
                f"document_{pdf_id}.pdf"
            )

            with open(pdf_path, "wb") as output_file:
                while True:
                    chunk = file.file.read(1024 * 1024)
                    if not chunk:
                        break
                    output_file.write(chunk)

            cursor.execute(
                """
                UPDATE documents
                SET pdf_path = %s
                WHERE pdf_id = %s
                """,
                (pdf_path, pdf_id)
            )

            uploaded_files.append({
                "pdf_id": pdf_id,
                "filename": file.filename,
                "pdf_path": pdf_path
            })

        conn.commit()

        for uploaded_file in uploaded_files:
            try:
                total_chunks = process_pdf(
                    pdf_id=uploaded_file["pdf_id"],
                    pdf_path=uploaded_file["pdf_path"]
                )

                uploaded_file["status"] = "processed"
                uploaded_file["total_chunks"] = total_chunks

            except Exception as e:
                uploaded_file["status"] = "processing_failed"
                uploaded_file["error"] = str(e)

        return {
            "message": "PDF upload processing completed",
            "uploaded_by": uid,
            "role_id": role_id,
            "files": uploaded_files
        }
      

    except HTTPException:
        conn.rollback()
        raise

    except Exception as e:
        conn.rollback()
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        cursor.close()
        conn.close()


def backfill_qdrant_chunk_ids():

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT chunk_id, pdf_id, chunk_number
            FROM chunks
        """)

        db_rows = cursor.fetchall()


        qdrant_points = {}
        offset = None

        while True:
            points, next_offset = qdrant.scroll(
                collection_name=COLLECTION_NAME,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False
            )

            for point in points:
                payload = point.payload or {}

                pdf_id = payload.get("pdf_id")
                chunk_number = payload.get("chunk_number")

                if pdf_id is not None and chunk_number is not None:
                    key = (int(pdf_id), int(chunk_number))
                    qdrant_points[key] = point.id

            if next_offset is None:
                break

            offset = next_offset

        updated = 0
        missing = 0

        for chunk_id, pdf_id, chunk_number in db_rows:

            key = (int(pdf_id), int(chunk_number))

            point_id = qdrant_points.get(key)

            if point_id is None:
                print(f"Qdrant point not found for {key}")
                missing += 1
                continue

            qdrant.set_payload(
                collection_name=COLLECTION_NAME,
                payload={
                    "chunk_id": int(chunk_id)
                },
                points=[point_id]
            )

            updated += 1

        print("Qdrant payload update completed.")
        print("Updated points:", updated)
        print("Points not found:", missing)

    finally:
        cursor.close()
        conn.close()


def extract_marks(question: str) -> int | None:
    """
    Extracts examination marks specified in the user's question.
    Handles patterns such as:
    - 'for 2 marks', 'for 7 marks', 'for 8 marks'
    - '2 marks', '7 mark', '8 marks'
    - '[2 marks]', '(7 marks)', '(8m)', '[5m]'
    - 'worth 7 marks', 'carrying 5 marks'
    """
    if not question:
        return None

    patterns = [
        r'(?:for|worth|carrying|of)?\s*\[?\s*\(?\s*(\d{1,2})\s*(?:marks?|mark|m)\b\)?\]?',
        r'\b(\d{1,2})\s*(?:marks?|mark)\b'
    ]
    for pattern in patterns:
        match = re.search(pattern, question, re.IGNORECASE)
        if match:
            try:
                m = int(match.group(1))
                if 1 <= m <= 20:
                    return m
            except ValueError:
                pass
    return None


def build_marks_guidance(marks: int | None) -> str:
    """
    Builds strict marks-based word count and structural guidelines following university exam standards.
    """
    if marks is None:
        return (
            "- MARKS ALLOTMENT: Not explicitly specified.\n"
            "- TARGET LENGTH: Appropriate academic depth based on question complexity (approx. 80–140 words).\n"
            "- STRUCTURE: Answer directly using complete, grammatically sound sentences, logical paragraphs, and bullet points where helpful."
        )
    elif marks <= 2:
        return (
            "- MARKS ALLOTMENT: 2 marks.\n"
            "- TARGET LENGTH: 40–60 words (STRICT CEILING: 60 words).\n"
            "- DEPTH & STRUCTURE: Provide a direct 2 to 3 sentence academic definition or core concept in complete sentences without subheadings, boilerplate, or introductory filler. Keep total length strictly between 40 and 60 words."
        )
    elif marks == 3:
        return (
            "- MARKS ALLOTMENT: 3 marks.\n"
            "- TARGET LENGTH: 60–90 words (STRICT CEILING: under 90 words).\n"
            "- DEPTH & STRUCTURE: Provide a brief definition sentence followed by 2–3 short, focused bullet points. Keep total length strictly between 60 and 90 words."
        )
    elif marks <= 5:
        return (
            f"- MARKS ALLOTMENT: {marks} marks.\n"
            "- TARGET LENGTH: 110–150 words (STRICT LIMIT: between 110 and 150 words).\n"
            "- DEPTH & STRUCTURE: Provide a concise, structured answer:\n"
            "  * A 2-sentence Overview / Aim explaining the concept (~35 words).\n"
            "  * A brief 4-step Algorithm summary (~60 words).\n"
            "  * Mathematical Formula & Representation (~30 words).\n"
            "STRICT CEILING: Do NOT write more than 145 words. Count your words carefully."
        )
    elif marks <= 7:
        return (
            f"- MARKS ALLOTMENT: {marks} marks.\n"
            "- TARGET LENGTH: 180–220 words (STRICT LIMIT: between 180 and 220 words).\n"
            "- DEPTH & STRUCTURE: Provide a structured academic answer of approximately 190–200 words divided into 4 concise sections:\n"
            "  * ### Introduction & Aim: 2 concise sentences explaining the purpose (~35 words).\n"
            "  * ### Core Representation: 2 concise sentences on binary/prosodic mapping (~35 words).\n"
            "  * ### Algorithm Steps: 5 brief numbered steps (~65 words).\n"
            "  * ### Significance & Formula: 2 concise sentences stating formula N = 2^n and practical significance (~40 words).\n"
            "STRICT CEILING: Do NOT exceed 210 words. Keep descriptions concise so the total stays strictly within 180–220 words."
        )
    else:
        return (
            f"- MARKS ALLOTMENT: {marks} marks.\n"
            "- TARGET LENGTH: 200–250 words (STRICT CEILING: under 250 words).\n"
            "- DEPTH & STRUCTURE: Provide an extensive, comprehensive university examination response of approximately 210–235 words structured with:\n"
            "  * ### Introduction & Background: Definition, context, and purpose.\n"
            "  * ### Architecture & Elements: Thorough breakdown of architectural layers, modules, or elements.\n"
            "  * ### Working & Algorithm Flow: Detailed step-by-step functioning and operational logic.\n"
            "  * ### Technical Details & Analysis: Concrete mathematical formulas, parameters, tables, or implementation details.\n"
            "STRICT CEILING: Do NOT exceed 250 words. Elaborate on available facts to achieve the 200–250 word target without hallucination."
        )


def execute_rag_pipeline(
    question: str,
    current_user: dict,
    requested_pdf_id: int | None = None,
    database_id: str | None = None
) -> dict:
    """
    Executes the Hybrid RAG pipeline (Dense vector search + BM25 sparse search + RRF fusion)
    with strict context grounding and anti-hallucination guardrails.
    """
    uid = current_user["uid"]

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        db_name = None
        if database_id:
            cursor.execute(
                "SELECT db_name, database_name FROM registered_databases WHERE database_id = %s",
                (database_id,)
            )
            db_row = cursor.fetchone()
            if db_row:
                db_name = db_row[0] or db_row[1]

        if current_user.get("role") == "admin":
            cursor.execute("SELECT pdf_id FROM documents")
            accessible_pdf_ids = [row[0] for row in cursor.fetchall()]
        else:
            cursor.execute(
                """
                SELECT DISTINCT d.pdf_id
                FROM documents d
                LEFT JOIN user_access ua
                    ON ua.pdf_id = d.pdf_id
                    AND ua.uid = %s
                WHERE d.uploaded_by = %s
                   OR ua.uid IS NOT NULL
                """,
                (uid, uid)
            )
            accessible_pdf_ids = [
                row[0] for row in cursor.fetchall()
            ]

        if requested_pdf_id is not None:
            if requested_pdf_id not in accessible_pdf_ids:
                raise HTTPException(
                    status_code=403,
                    detail="You do not have access to this PDF"
                )
            pdf_ids_to_search = [requested_pdf_id]
        else:
            if not accessible_pdf_ids:
                return {
                    "message": "No accessible documents found",
                    "pdf_id": None,
                    "database_id": database_id,
                    "database_name": db_name,
                    "pdfs_searched": [],
                    "question": question,
                    "answer": "I could not find sufficient information in the available documents to answer this question.",
                    "chunks_used": 0
                }
            pdf_ids_to_search = accessible_pdf_ids

        pdf_filter = Filter(
            should=[
                FieldCondition(
                    key="pdf_id",
                    match=MatchValue(value=pdf_id)
                )
                for pdf_id in pdf_ids_to_search
            ]
        )

        question_vector = generate_embedding(question)

        search_result = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=question_vector,
            query_filter=pdf_filter,
            search_params=SearchParams(exact=True),
            limit=20,
            with_payload=True
        )

        retrieved_points = search_result.points
        vector_results = []

        for point in retrieved_points:
            payload = point.payload or {}
            chunk_text = payload.get("text", "")

            if not chunk_text.strip():
                continue

            chunk_id = payload.get("chunk_id")
            if chunk_id is None:
                continue

            vector_results.append({
                "chunk_id": int(chunk_id),
                "pdf_id": payload.get("pdf_id"),
                "chunk_number": payload.get("chunk_number", "Unknown"),
                "text": chunk_text
            })

        bm25_results = bm25_search(
            question=question,
            pdf_ids=pdf_ids_to_search,
            top_k=20
        )

        final_chunks = reciprocal_rank_fusion(
            vector_results=vector_results,
            bm25_results=bm25_results,
            k=60,
            top_k=8
        )

        print(f"[RAG] Vector matches: {len(vector_results)}, BM25 matches: {len(bm25_results)}, RRF fused: {len(final_chunks)}")

        if not final_chunks:
            return {
                "message": "No relevant chunks found",
                "pdf_id": requested_pdf_id,
                "database_id": database_id,
                "database_name": db_name,
                "pdfs_searched": pdf_ids_to_search,
                "question": question,
                "answer": "I could not find sufficient information in the available documents to answer this question.",
                "chunks_used": 0
            }

        context_parts = []
        for chunk in final_chunks:
            chunk_text = chunk.get("text", "").strip()
            if chunk_text:
                pdf_id = chunk.get("pdf_id", "Unknown")
                chunk_number = chunk.get("chunk_number", "Unknown")
                context_parts.append(
                    f"[Document ID: {pdf_id}, Chunk: {chunk_number}]\n{chunk_text}"
                )

        context = "\n\n".join(context_parts)

        if not context.strip():
            return {
                "message": "Retrieved chunks contain no readable text",
                "pdf_id": requested_pdf_id,
                "database_id": database_id,
                "database_name": db_name,
                "pdfs_searched": pdf_ids_to_search,
                "question": question,
                "answer": "I could not find sufficient information in the available documents to answer this question.",
                "chunks_used": 0
            }

        detected_marks = extract_marks(question)
        marks_guidance = build_marks_guidance(detected_marks)

        prompt = f"""You are DocuMind, an intelligent academic examination assistant.

Your task is to answer the user's question using ONLY the provided document excerpts below.

CRITICAL INSTRUCTIONS:
1. STRICT CONTEXT GROUNDING: Base your answer strictly on the provided excerpts. Do NOT assume, extrapolate, or introduce external facts. Understand the user's intent and match terms flexibly (e.g., "Experiment 8" matches "Experiment No. 08" or "Exp 8", "Student" matches student details).
2. INSUFFICIENT INFORMATION: If the provided excerpts do not contain sufficient information to answer the question, you MUST respond EXACTLY with:
"I could not find sufficient information in the available documents to answer this question."
Do NOT provide explanations, apologies, or filler when information is missing.
3. ACADEMIC WRITING & FORMATTING:
- Use complete, grammatically sound, well-punctuated sentences.
- Maintain logical flow between points with appropriate paragraph spacing.
- Use section headings (e.g. ### Overview, ### Architecture, ### Algorithm), bullet points, numbered steps, or markdown tables wherever helpful.
- Highlight key technical terms using bold text (e.g. **Pingala**, **Laghu**, **Guru**).
- Avoid conversational filler (such as "Sure, here is the answer", "Based on the text").
4. MARKS-BASED ANSWER LENGTH & DEPTH:
{marks_guidance}
- IMPORTANT: Ensure the final answer length closely adheres to the target word-count range for the specified marks.
- NEVER compromise factual accuracy or invent imaginary facts to satisfy a word count. If the context contains limited facts, state all relevant facts clearly and accurately without hallucination.

DOCUMENT EXCERPTS:
{context}

USER QUESTION:
{question}

ANSWER:"""

        response = ollama.generate(
            model="llama3.2",
            prompt=prompt,
            options={
                "temperature": 0.1,
                "seed": 42
            }
        )

        answer = response["response"].strip()

        matched_pdf_id = final_chunks[0].get("pdf_id") if final_chunks else None
        try:
            cursor.execute(
                """
                INSERT INTO questions
                    (uid, pdf_id, question, answer)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    uid,
                    matched_pdf_id,
                    question,
                    answer
                )
            )
            conn.commit()
        except Exception as log_err:
            print("[RAG] Questions log warning:", log_err)

        return {
            "message": "Question answered successfully",
            "pdf_id": requested_pdf_id,
            "database_id": database_id,
            "database_name": db_name,
            "pdfs_searched": pdf_ids_to_search,
            "question": question,
            "answer": answer,
            "marks": detected_marks,
            "chunks_used": len(context_parts)
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception as e:
        conn.rollback()
        print("Question answering error:", str(e))
        raise HTTPException(
            status_code=500,
            detail="Failed to answer the question. Check server logs."
        )

    finally:
        cursor.close()
        conn.close()


@app.post("/ask")
def ask_question(request: Request, data: AskRequest):
    current_user = get_current_user(request)

    question = data.question.strip()
    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    return execute_rag_pipeline(
        question=question,
        current_user=current_user,
        requested_pdf_id=data.pdf_id,
        database_id=data.database_id
    )


@app.post("/ask-database", response_model=AskDatabaseResponse)
def ask_database_endpoint(request: Request, data: AskDatabaseRequest):
    current_user = get_current_user(request)

    question = data.question.strip()
    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    database_id = data.database_id.strip()
    if not database_id:
        raise HTTPException(
            status_code=400,
            detail="Please select a valid database."
        )

    conn = get_db_connection()
    db_row = None
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT db_name, database_name FROM registered_databases WHERE database_id = %s",
                (database_id,)
            )
            db_row = cur.fetchone()
    finally:
        conn.close()

    db_name = (db_row[0] or db_row[1] or "").strip().lower() if db_row else ""

    if "student" in db_name or db_name == "rag":
        rag_result = execute_rag_pipeline(
            question=question,
            current_user=current_user,
            requested_pdf_id=None,
            database_id=database_id
        )
        return AskDatabaseResponse(
            success=True,
            question=question,
            sql_query="",
            results=[],
            answer=rag_result["answer"]
        )

    try:
        result = process_nl2sql(
            database_id=database_id,
            question=question,
            current_user=current_user
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        print("[ERROR /ask-database]:", str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Text-to-SQL processing error: {str(e)}"
        )


@app.post("/admin/databases")
def register_database(
    data: DatabaseRegisterRequest,
    request: Request
):
    current_user = get_current_user(request)

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    if data.db_type.lower() != "postgresql":
        raise HTTPException(
            status_code=400,
            detail="Only PostgreSQL databases are supported currently"
        )

    try:
        test_conn = psycopg2.connect(
            host=data.host,
            port=data.port,
            database=data.db_name,
            user=data.username,
            password=data.password,
            connect_timeout=5
        )
        test_conn.close()

    except psycopg2.Error:
        raise HTTPException(
            status_code=400,
            detail="Database connection failed. Check the credentials and connection details."
        )

    encrypted_password = encrypt_password(data.password)

    conn = get_db_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:

            user_ids = list(set(data.assigned_user_ids))

            if user_ids:
                cur.execute(
                    """
                    SELECT uid
                    FROM users
                    WHERE uid = ANY(%s)
                    """,
                    (user_ids,)
                )

                existing_users = {
                    row["uid"] for row in cur.fetchall()
                }

                if existing_users != set(user_ids):
                    raise HTTPException(
                        status_code=400,
                        detail="One or more assigned users do not exist"
                    )

            cur.execute(
                """
                INSERT INTO registered_databases
                (
                    database_name,
                    db_type,
                    host,
                    port,
                    db_name,
                    db_username,
                    encrypted_password,
                    created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING database_id
                """,
                (
                    data.database_name,
                    data.db_type.lower(),
                    data.host,
                    data.port,
                    data.db_name,
                    data.username,
                    encrypted_password,
                    current_user["uid"]
                )
            )

            database_id = cur.fetchone()["database_id"]

            if not user_ids:
                cur.execute("SELECT uid FROM users")
                user_ids = [row["uid"] for row in cur.fetchall()]

            for uid in user_ids:
                cur.execute(
                    """
                    INSERT INTO database_user_access
                    (database_id, uid, granted_by)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (database_id, uid) DO NOTHING
                    """,
                    (
                        database_id,
                        uid,
                        current_user["uid"]
                    )
                )

        conn.commit()

        return {
            "message": "Database registered successfully",
            "database_id": str(database_id)
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to register database"
        )

    finally:
        conn.close()


@app.get("/databases/accessible")
def get_accessible_databases(request: Request):

    current_user = get_current_user(request)
    user_uid = current_user.get("uid")
    user_role = str(current_user.get("role", "")).strip().lower()

    print(f"[DEBUG /databases/accessible] Request from uid={user_uid}, role={user_role}")

    conn = get_db_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:

            cur.execute(
                """
                SELECT database_id, database_name, db_name
                FROM registered_databases
                WHERE is_active = TRUE
                ORDER BY created_at DESC
                """
            )

            databases = cur.fetchall()
            print(f"[DEBUG /databases/accessible] Found {len(databases)} accessible databases for uid={user_uid}")

        return {
            "databases": [
                {
                    "database_id": str(db["database_id"]),
                    "db_name": db["db_name"] if db["db_name"] else db.get("database_name", "")
                }
                for db in databases
            ]
        }

    except HTTPException:
        raise

    except Exception as e:
        print("[ERROR /databases/accessible]:", e)
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch accessible databases"
        )

    finally:
        conn.close()


# @app.get("/databases/available")
# def get_available_databases(
#     current_user: dict = Depends(get_current_user),
#     db: Session = Depends(get_db)
# ):
#     databases = db.query(RegisteredDatabase).filter(
#         RegisteredDatabase.is_active == True
#     ).all()

#     return [
#         {
#             "database_id": database.database_id,
#             "db_name": database.db_name
#         }
#         for database in databases
#     ]
    

# @app.delete("/admin/revoke-access")
# def revoke_access(
#     data: GrantAccessRequest,
#     request: Request
# ):

#     current_user = get_current_user(request)

#     if current_user["role"] != "admin":
#         raise HTTPException(
#             status_code=403,
#             detail="Only admin can revoke access"
#         )

#     conn = get_db_connection()
#     cursor = conn.cursor()

#     try:

#         cursor.execute(
#             """
#             DELETE FROM user_access
#             WHERE pdf_id = %s
#             AND uid = %s
#             """,
#             (
#                 data.pdf_id,
#                 data.uid
#             )
#         )

#         if cursor.rowcount == 0:
#             raise HTTPException(
#                 status_code=404,
#                 detail="Access record not found"
#             )

#         conn.commit()

#         return {
#             "message": "Access revoked successfully",
#             "pdf_id": data.pdf_id,
#             "uid": data.uid
#         }

#     except HTTPException:
#         conn.rollback()
#         raise

#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(
#             status_code=500,
#             detail=str(e)
#         )

#     finally:
#         cursor.close()
#         conn.close()


# @app.post("/auth/login")
# def login(data: LoginRequest,response:Response):

#     conn = get_db_connection()
#     cursor = conn.cursor()

#     try:

#         cursor.execute(
#             """
#             SELECT uid, password, role_id
#             FROM users
#             WHERE email = %s
#             """,
#             (data.email,)
#         )

#         user = cursor.fetchone()

#         if not user:
#             raise HTTPException(
#                 status_code=401,
#                 detail="Invalid email or password"
#             )

#         uid = user[0]
#         stored_password = user[1]
#         role_id = user[2]

#         if not verify_password(
#             data.password,
#             stored_password
#         ):
#             raise HTTPException(
#                 status_code=401,
#                 detail="Invalid email or password"
#             )
#         cursor.execute(
#             """
#             SELECT role_name
#             FROM roles
#             WHERE role_id = %s
#             """,
#             (role_id,)
#         )

#         role = cursor.fetchone()

#         if not role:
#             raise HTTPException(
#                 status_code=500,
#                 detail="Role not found"
#             )

#         role_name = role[0]

#         access_token = create_access_token(uid=uid, role=role_name)
#         refresh_token = create_refresh_token(uid=uid)

#         token_hash = hash_refresh_token(refresh_token)

#         cursor.execute(
#             """
#             INSERT INTO refresh_tokens
#             (uid, token_hash, expires_at)
#             VALUES (%s, %s, %s)
#             """,
#             (
#                 uid,
#                 token_hash,
#                 datetime.now(timezone.utc) + timedelta(days=7)
#             )
#         )

#         conn.commit()

#         response.set_cookie(
#            key="access_token",
#            value =access_token,
#            httponly=True,
#            secure=False,
#            samesite="lax",
#            max_age=30*60
#         )

#         response.set_cookie(
#             key="refresh_token",
#             value=refresh_token,
#             httponly=True,
#             samesite="lax",
#             max_age=7*24*60*60
#         )
#         return {
#             "message": "Login successful",
#             "uid": uid,
#             "role": role_name
#         }

#     except HTTPException:

#         raise

#     except Exception as e:

#         raise HTTPException(
#             status_code=500,
#             detail=str(e)
#         )

#     finally:

#         cursor.close()
#         conn.close()