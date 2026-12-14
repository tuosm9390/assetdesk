from pydantic import BaseModel, ConfigDict, EmailStr

from app.models.user import UserRole


class DepartmentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    name: str
    job_title: str
    role: str
    status: str
    department: DepartmentSummary | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class DemoLoginRequest(BaseModel):
    role: UserRole


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary


class DemoAccountInfo(BaseModel):
    role: UserRole
    label: str
    description: str
    email: EmailStr
    name: str
    department: str


class DemoAccountsResponse(BaseModel):
    demo_mode: bool
    accounts: list[DemoAccountInfo]


class DemoResetResponse(BaseModel):
    status: str
    message: str
    counts: dict[str, int]


class WorkspaceOverviewResponse(BaseModel):
    role: str
    my_assets_count: int
    my_licenses_count: int
    my_open_tickets_count: int
    total_assets_count: int | None = None
    in_stock_assets_count: int | None = None
    open_tickets_count: int | None = None
    urgent_tickets_count: int | None = None
    total_licenses_count: int | None = None
    kb_articles_count: int
