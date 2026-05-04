from fastapi import FastAPI, UploadFile, File, Depends, HTTPException, Form
from app.database import Post, get_async_session, create_db_and_tables, User
from app.schemas import PostCreate, PostResponse, UserRead, UserCreate, UserUpdate
from sqlalchemy.ext.asyncio import AsyncSession
from contextlib import asynccontextmanager
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.images import imagekit
from fastapi_users import FastAPIUsers
import shutil
import os
import uuid
import tempfile
from app.user import current_active_user, fast_api_users, auth_backend
from app.database import get_user_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield

app = FastAPI(lifespan=lifespan)
app.include_router(fast_api_users.get_auth_router(auth_backend), prefix="/auth/jwt", tags=["auth"])
app.include_router(fast_api_users.get_register_router(UserRead, UserCreate), prefix="/auth", tags=["auth"])
app.include_router(fast_api_users.get_reset_password_router(), prefix="/users", tags=["users"])
app.include_router(fast_api_users.get_verify_router(UserRead), prefix="/users", tags=["users"])
app.include_router(fast_api_users.get_users_router(UserRead, UserUpdate), prefix="/users", tags=["users"])

@app.post("/upload/")
async def upload_file(
    caption: str = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session)
):
    temp_file_path = None
    post = None

    try:
        filename = str(file.filename)

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=os.path.splitext(filename)[1]
        ) as temp_file:
            shutil.copyfileobj(file.file, temp_file)
            temp_file_path = temp_file.name

        with open(temp_file_path, "rb") as uploaded_file:
            upload_response = imagekit.files.upload(
                file=uploaded_file,
                file_name=filename,
                folder="food_furti_uploads/",
                tags=["Backend-Upload"],
                use_unique_file_name=True
            )

        if getattr(upload_response, "url", None):
            post = Post(
                user_id=user.id,
                caption=caption,
                url=upload_response.url,
                file_type="video" if (file.content_type or "").startswith("video/") else "image",
                file_name=upload_response.name
            )

            session.add(post)
            await session.commit()
            await session.refresh(post)

            return post

        raise HTTPException(500, detail="Upload succeeded but no URL returned")

    except Exception as e:
        raise HTTPException(500, detail=str(e))

    finally:
        await file.close()

        if temp_file_path and os.path.exists(temp_file_path):
            os.unlink(temp_file_path)

@app.get("/posts/")
async def get_posts(session=Depends(get_async_session), user: User = Depends(current_active_user)):
    result = await session.execute(text("SELECT * FROM posts"))
    posts = result.fetchall()

    return [
        {
            "id": post.id,
            "user_id": post.user_id,
            "caption": post.caption,
            "url": post.url,
            "file_type": post.file_type,
            "file_name": post.file_name,
            "created_at": post.created_at,
            "email": user.email if post.user_id == user.id else None,
            "isOwner": post.user_id == user.id
        }
        for post in posts
    ]

@app.delete("/posts/{post_id}")

async def delete_post(post_id : str, session :AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    try:
      post_uuid = uuid.UUID(post_id)
      result = await session.execute(select(Post).where(Post.id == post_uuid))
      post = result.scalars().first()
      if not post:
        raise HTTPException(404, detail="Post not found")
      if post.user_id != user.id:
        raise HTTPException(403, detail="Not authorized to delete this post")
      await session.delete(post)
      await session.commit()
      return {"detail": "Post deleted successfully"}

    except Exception as e:
        raise HTTPException(500, detail=str(e))