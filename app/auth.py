"""
DHRUVA Address Validation System - OAuth2 Authentication

JWT-based authentication with refresh tokens.
"""

from datetime import datetime, timedelta
from typing import Optional, List, Tuple
import uuid
import pytz
from passlib.context import CryptContext
from jose import jwt, JWTError
from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.config import get_settings
from app.database import get_db
from app.db_models import User
from app.schemas import Token, TokenPayload, UserCreate

import logging

logger = logging.getLogger(__name__)

IST = pytz.timezone('Asia/Kolkata')

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


class AuthenticationError(Exception):
    """Raised when authentication fails."""
    pass


class AuthService:
    """
    OAuth2 authentication service.
    
    Features:
    - Password hashing (bcrypt)
    - JWT token issuance
    - Refresh token support
    - Scope-based authorization
    """
    
    def __init__(self):
        settings = get_settings()
        self.secret_key = settings.jwt_secret_key
        self.algorithm = settings.jwt_algorithm
        self.access_token_expire = timedelta(minutes=settings.access_token_expire_minutes)
        self.refresh_token_expire = timedelta(days=settings.refresh_token_expire_days)
        
        if not self.secret_key:
            raise ValueError("JWT_SECRET_KEY environment variable is not set")
    
    def hash_password(self, password: str) -> str:
        """Hash password using bcrypt."""
        return pwd_context.hash(password)
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify password against hash."""
        return pwd_context.verify(plain_password, hashed_password)
    
    def create_user(self, db: Session, user_data: UserCreate) -> User:
        """
        Create new user account.
        
        Args:
            db: Database session
            user_data: User registration data
            
        Returns:
            Created User object
            
        Raises:
            AuthenticationError: If email already exists
        """
        # Check if email exists
        existing = db.query(User).filter(User.email == user_data.email).first()
        if existing:
            raise AuthenticationError("Email already registered")
        
        # Create user
        user = User(
            email=user_data.email,
            hashed_password=self.hash_password(user_data.password),
            full_name=user_data.full_name,  # Note: Should be encrypted
            is_active=True,
            is_verified=False
        )
        
        db.add(user)
        db.commit()
        db.refresh(user)
        
        logger.info(f"User created: {user.email}")
        return user
    
    def authenticate_user(
        self, 
        db: Session, 
        email: str, 
        password: str
    ) -> Optional[User]:
        """
        Authenticate user by email and password.
        
        Args:
            db: Database session
            email: User email
            password: Plain text password
            
        Returns:
            User object if authenticated, None otherwise
        """
        user = db.query(User).filter(User.email == email).first()
        
        if not user:
            logger.warning(f"Login failed: user not found - {email}")
            return None
        
        if not self.verify_password(password, user.hashed_password):
            logger.warning(f"Login failed: invalid password - {email}")
            return None
        
        if not user.is_active:
            logger.warning(f"Login failed: user inactive - {email}")
            return None
        
        logger.info(f"User authenticated: {email}")
        return user
    
    def create_access_token(
        self, 
        user_id: str, 
        scopes: List[str] = None
    ) -> str:
        """
        Create JWT access token.
        
        Args:
            user_id: User's UUID
            scopes: List of permission scopes
            
        Returns:
            Encoded JWT token
        """
        now = datetime.now(IST)
        expire = now + self.access_token_expire
        
        payload = {
            "sub": user_id,
            "exp": expire,
            "iat": now,
            "type": "access",
            "scopes": scopes or [],
            "jti": str(uuid.uuid4())
        }
        
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
    
    def create_refresh_token(self, user_id: str) -> str:
        """
        Create JWT refresh token.
        
        Args:
            user_id: User's UUID
            
        Returns:
            Encoded JWT refresh token
        """
        now = datetime.now(IST)
        expire = now + self.refresh_token_expire
        
        payload = {
            "sub": user_id,
            "exp": expire,
            "iat": now,
            "type": "refresh",
            "jti": str(uuid.uuid4())
        }
        
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
    
    def create_tokens(
        self, 
        user_id: str, 
        scopes: List[str] = None
    ) -> Token:
        """
        Create access and refresh tokens.
        
        Args:
            user_id: User's UUID
            scopes: Permission scopes
            
        Returns:
            Token object with both tokens
        """
        access_token = self.create_access_token(user_id, scopes)
        refresh_token = self.create_refresh_token(user_id)
        
        return Token(
            access_token=access_token,
            token_type="bearer",
            expires_in=int(self.access_token_expire.total_seconds()),
            refresh_token=refresh_token
        )
    
    def verify_token(self, token: str, token_type: str = "access") -> TokenPayload:
        """
        Verify and decode JWT token.
        
        Args:
            token: JWT token string
            token_type: Expected token type ("access" or "refresh")
            
        Returns:
            TokenPayload with decoded data
            
        Raises:
            AuthenticationError: If token is invalid
        """
        try:
            payload = jwt.decode(
                token, 
                self.secret_key, 
                algorithms=[self.algorithm]
            )
            
            # Verify token type
            if payload.get("type") != token_type:
                raise AuthenticationError(f"Invalid token type: expected {token_type}")
            
            return TokenPayload(
                sub=payload["sub"],
                exp=datetime.fromtimestamp(payload["exp"], tz=IST),
                iat=datetime.fromtimestamp(payload["iat"], tz=IST),
                scopes=payload.get("scopes", [])
            )
            
        except JWTError as e:
            raise AuthenticationError(f"Invalid token: {e}")
    
    def refresh_access_token(
        self, 
        refresh_token: str, 
        scopes: List[str] = None
    ) -> Token:
        """
        Create new access token from refresh token.
        
        Args:
            refresh_token: Valid refresh token
            scopes: Scopes for new access token
            
        Returns:
            New Token with fresh access token
        """
        payload = self.verify_token(refresh_token, token_type="refresh")
        return self.create_tokens(payload.sub, scopes)


# Singleton instance
_auth_service: Optional[AuthService] = None


def get_auth_service() -> AuthService:
    """Get or create auth service singleton."""
    global _auth_service
    if _auth_service is None:
        _auth_service = AuthService()
    return _auth_service


# FastAPI Dependencies

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    """
    FastAPI dependency to get current authenticated user.
    
    Usage:
        @app.get("/protected")
        async def protected_route(user: User = Depends(get_current_user)):
            ...
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        auth_service = get_auth_service()
        payload = auth_service.verify_token(token, token_type="access")
        user_id = payload.sub
        
    except AuthenticationError:
        raise credentials_exception
    
    user = db.query(User).filter(User.id == user_id).first()
    
    if user is None:
        raise credentials_exception
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
    
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Dependency for routes requiring active user.
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    return current_user


def require_scopes(required_scopes: List[str]):
    """
    Dependency factory for scope-based authorization.
    
    Usage:
        @app.get("/admin", dependencies=[Depends(require_scopes(["admin"]))])
        async def admin_route():
            ...
    """
    async def scope_checker(
        token: str = Depends(oauth2_scheme)
    ):
        auth_service = get_auth_service()
        payload = auth_service.verify_token(token, token_type="access")
        
        for scope in required_scopes:
            if scope not in payload.scopes:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required scope: {scope}"
                )
        
        return payload
    
    return scope_checker
