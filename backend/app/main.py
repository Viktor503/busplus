from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .dependencies import get_query_token, get_token_header
from .routers import admin as admin_router
from .routers import users
from .routers import bus_management
from .routers import late

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(users.router)
app.include_router(bus_management.router)
app.include_router(late.router)
app.include_router(
    admin_router.router,
    prefix="/admin",
    tags=["admin"],
)