"""Approvals reads, mounted at /api/v1/approvals: the GHG queue (ghg_api) and staff change and
edit-access requests (requests_api)."""

from ninja import Router

from approvals.ghg_api import router as ghg_router
from approvals.requests_api import router as requests_router

router = Router(tags=["approvals"], by_alias=True)
router.add_router("", ghg_router)
router.add_router("", requests_router)
