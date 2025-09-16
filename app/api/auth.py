from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.schemas.user import (
    UserCreate, UserLogin, UserResponse, Token, 
    EmailConfirmRequest, EmailConfirmVerify,
    PasswordResetRequest, PasswordResetConfirm, PasswordChange
)
from app.services.auth_services import AuthService

router = APIRouter(prefix="/auth", tags=["authentication"])
security = HTTPBearer()
auth_service = AuthService()

@router.post("/register")
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register new user and send confirmation email"""
    # Store user data in Redis temporarily
    auth_service.redis_client.hset(
        f"registration:{user_data.email}",
        mapping={
            "password": user_data.password,
            "first_name": user_data.first_name or "",
            "last_name": user_data.last_name or ""
        }
    )
    auth_service.redis_client.expire(f"registration:{user_data.email}", 600)  # 10 minutes
    
    return await auth_service.register_user(db, user_data)

@router.post("/confirm-email")
async def confirm_email(confirmation: EmailConfirmVerify, db: Session = Depends(get_db)):
    """Confirm email with verification code"""
    return await auth_service.confirm_email(db, confirmation.email, confirmation.code)

@router.post("/login", response_model=Token)
async def login(login_data: UserLogin, db: Session = Depends(get_db)):
    """Login user and return access token"""
    return await auth_service.login_user(db, login_data)

@router.post("/refresh", response_model=Token)
async def refresh_token(refresh_token: str):
    """Refresh access token using refresh token"""
    result = await auth_service.refresh_token(refresh_token)
    return result

@router.post("/password-reset-request")
async def request_password_reset(reset_data: PasswordResetRequest, db: Session = Depends(get_db)):
    """Request password reset"""
    return await auth_service.request_password_reset(db, reset_data.email)

@router.post("/password-reset-confirm")
async def confirm_password_reset(reset_data: PasswordResetConfirm, db: Session = Depends(get_db)):
    """Confirm password reset with token"""
    return await auth_service.confirm_password_reset(db, reset_data.token, reset_data.new_password)

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get current user information"""
    user = auth_service.get_current_user(db, credentials.credentials)
    return user

@router.post("/change-password")
async def change_password(
    password_data: PasswordChange,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Change user password"""
    user = auth_service.get_current_user(db, credentials.credentials)
    return await auth_service.change_password(db, user, password_data.current_password, password_data.new_password)