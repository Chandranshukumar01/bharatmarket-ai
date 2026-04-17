from fastapi import APIRouter

from .sdk import router as sdk_router
from .playground import router as playground_router
from .examples import router as examples_router
from .status import router as status_router

# The main router for the developer domain
router = APIRouter(tags=["developer"])

# Include sub-routers
router.include_router(sdk_router)
router.include_router(playground_router)
router.include_router(examples_router)
router.include_router(status_router)
