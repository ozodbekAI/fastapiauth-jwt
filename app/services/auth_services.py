from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from datetime import datetime, timedelta
from typing import Optional
import redis
import uuid

from app.models.user import User, EmailConfirmation, PasswordReset
from app.schemas.user import UserCreate, UserLogin
from app.core.security import SecurityManager
from app.core.config import settings
from app.services.email_service import EmailService

security = SecurityManager(secret_key=settings.SECRET_KEY, algorithm=settings.ALGORITHM)
email_service = EmailService()

class AuthService:
    def __init__(self):
        self.redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

    async def register_user(self, db: Session, user_data: UserCreate) -> dict:
        existing_user = db.query(User).filter(User.email == user_data.email).first()
        if existing_user:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

        # Avval email_confirmations da bor yoki yo'qligini tekshirish
        existing_confirmation = db.query(EmailConfirmation).filter(
            EmailConfirmation.email == user_data.email,
            EmailConfirmation.is_used == False
        ).first()

        confirmation_code = security.generate_confirmation_code()

        if existing_confirmation:
            
            existing_confirmation.code = confirmation_code
            existing_confirmation.expires_at = datetime.utcnow() + timedelta(minutes=15)
        else:
            
            confirmation = EmailConfirmation(
                email=user_data.email,
                code=confirmation_code,
                expires_at=datetime.utcnow() + timedelta(minutes=15)
            )
            db.add(confirmation)

        db.commit()
        print("Confirmation code:", confirmation_code)  # For testing purposes
        await email_service.send_confirmation_email(user_data.email, confirmation_code)
        return {"message": "Confirmation code sent to email", "email": user_data.email}
        

    async def confirm_email(self, db: Session, email: str, code: str) -> dict:
        confirmation = db.query(EmailConfirmation).filter(
            EmailConfirmation.email == email,
            EmailConfirmation.code == code,
            EmailConfirmation.expires_at > datetime.utcnow(),
            EmailConfirmation.is_used == False
        ).first()

        if not confirmation:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired confirmation code")

        user_data_key = f"registration:{email}"
        user_data = self.redis_client.hgetall(user_data_key)

        if not user_data:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No registration data found")

        hashed_password = security.get_password_hash(user_data['password'])

        user = User(
            email=email,
            hashed_password=hashed_password,
            first_name=user_data.get('first_name'),
            last_name=user_data.get('last_name'),
            is_active=True,
            is_verified=True
        )

        db.add(user)
        confirmation.is_used = True
        db.commit()
        db.refresh(user)

        self.redis_client.delete(user_data_key)

        return {"message": "Email confirmed and user registered successfully"}
    

    async def login_user(self, db: Session, login_data: UserLogin) -> dict:
        user = db.query(User).filter(User.email == login_data.email).first()

        if not user or not security.verify_password(login_data.password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        if not user.is_active or not user.is_verified:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not active or verified")
        
        access_token = security.create_access_token(
            data = {"sub": user.email, "user_id": user.id},
            expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        )

        refresh_token = security.create_refresh_token(
            data = {"sub": user.email, "user_id": user.id},
            expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_MINUTES)
        )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer"
        }
    
    async def refresh_token(self, token: str) -> dict:
        payload = security.verify_token(token, "refresh")
        user_email = payload.get("sub")
        user_id = payload.get("user_id")

        if not user_email or not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        
        access_token = security.create_access_token(
            data = {"sub": user_email, "user_id": user_id},
            expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        )

        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
    

    async def request_password_reset(self, db: Session, email: str) -> dict:
        user = db.query(User).filter(User.email == email).first()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
        reset_token = str(uuid.uuid4())
        password_reset = PasswordReset(
            user_id=user.id,
            token=reset_token,
            expires_at=datetime.utcnow() + timedelta(minutes=60)
        )

        db.add(password_reset)
        db.commit()

        reset_link = f"http://example.com/reset-password?token={reset_token}"
        await email_service.send_password_reset_email(email, reset_link)

        return {"message": "Password reset link sent to email"}
    
    async def confirm_password_reset(self, db: Session, token: str, new_password: str) -> dict:
        password_reset = db.query(PasswordReset).filter(
            PasswordReset.token == token,
            PasswordReset.is_used == False,
            PasswordReset.expires_at > datetime.utcnow()
        ).first()

        if not password_reset:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired reset token"
            )

        # Update user password
        user = db.query(User).filter(User.id == password_reset.user_id).first()
        user.hashed_password = security.get_password_hash(new_password)
        password_reset.is_used = True
        
        db.commit()

        return {"message": "Password reset successfully"}
    
    def get_current_user(self, db: Session, token: str) -> User:
        payload = security.verify_token(token)
        user_email = payload.get("sub")
        
        if not user_email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials"
            )
        
        user = db.query(User).filter(User.email == user_email).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )
        
        return user

    async def change_password(self, db: Session, user: User, current_password: str, new_password: str) -> dict:
        if not security.verify_password(current_password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect"
            )

        user.hashed_password = security.get_password_hash(new_password)
        db.commit()

        return {"message": "Password changed successfully"}