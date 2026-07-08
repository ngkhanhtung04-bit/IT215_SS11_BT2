from datetime import datetime, timezone
from typing import Any, Optional
import fastapi
from fastapi import FastAPI, HTTPException, Request, Depends, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import create_engine, Column, Integer, String, Float
from sqlalchemy.orm import declarative_base, sessionmaker, Session

DATABASE_URL = "mysql+pymysql://root:password@localhost:3306/smarthome_db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class SmartHomePlanModel(Base):
    __tablename__ = "smart_home_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    plan_code = Column(String(50), nullable=False, unique=True)
    plan_name = Column(String(255), nullable=False)
    device_quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class SmartHomePlanCreate(BaseModel):
    plan_code: str = Field(..., description="Mã gói thiết bị")
    plan_name: str = Field(..., description="Tên gói thiết bị")
    device_quantity: int = Field(..., description="Số lượng thiết bị đi kèm")
    price: float = Field(..., description="Đơn giá gói sản phẩm")

    @field_validator("plan_code")
    @classmethod
    def validate_plan_code(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Mã gói thiết bị không được để trống")
        return value.strip()

    @field_validator("plan_name")
    @classmethod
    def validate_plan_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Tên gói thiết bị không được để trống")
        return value.strip()

    @field_validator("device_quantity")
    @classmethod
    def validate_device_quantity(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Số lượng thiết bị phải là số nguyên lớn hơn 0")
        return value

    @field_validator("price")
    @classmethod
    def validate_price(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("Đơn giá gói sản phẩm phải lớn hơn 0")
        return value


def format_response(
    status_code: int,
    message: str,
    error: Optional[str],
    data: Any,
    path: str,
) -> dict:
    return {
        "statusCode": status_code,
        "message": message,
        "error": error,
        "data": data,
        "path": path,
        "timestamp": datetime.now(timezone.utc)
        .isoformat()
        .replace("+00:00", "Z"),
    }


app = FastAPI(title="Hệ thống Quản lý Gói Thiết bị Nhà thông minh")


@app.post(
    "/smart-home-plans",
    status_code=status.HTTP_201_CREATED,
    response_model=None,
)
def create_smart_home_plan(
    payload: SmartHomePlanCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    existing_plan = (
        db.query(SmartHomePlanModel)
        .filter(SmartHomePlanModel.plan_code == payload.plan_code)
        .first()
    )
    if existing_plan:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Plan code already exists",
        )

    try:
        new_plan = SmartHomePlanModel(
            plan_code=payload.plan_code,
            plan_name=payload.plan_name,
            device_quantity=payload.device_quantity,
            price=payload.price,
        )
        db.add(new_plan)
        db.commit()
        db.refresh(new_plan)

        data_resp = {
            "id": new_plan.id,
            "plan_code": new_plan.plan_code,
            "plan_name": new_plan.plan_name,
            "device_quantity": new_plan.device_quantity,
            "price": new_plan.price,
        }
        return format_response(
            status_code=201,
            message="Thêm gói thiết bị mới thành công",
            error=None,
            data=data_resp,
            path=request.url.path,
        )

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống: {str(e)}",
        )


@app.get("/smart-home-plans", response_model=None)
def get_all_smart_home_plans(request: Request, db: Session = Depends(get_db)):
    plans = db.query(SmartHomePlanModel).all()

    list_data = [
        {
            "id": plan.id,
            "plan_code": plan.plan_code,
            "plan_name": plan.plan_name,
            "device_quantity": plan.device_quantity,
            "price": plan.price,
        }
        for plan in plans
    ]

    return format_response(
        status_code=200,
        message="Lấy danh sách thành công",
        error=None,
        data=list_data,
        path=request.url.path,
    )


@app.get("/smart-home-plans/{plan_id}", response_model=None)
def get_smart_home_plan_detail(
    plan_id: int, request: Request, db: Session = Depends(get_db)
):
    plan = (
        db.query(SmartHomePlanModel)
        .filter(SmartHomePlanModel.id == plan_id)
        .first()
    )

    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )

    data_resp = {
        "id": plan.id,
        "plan_code": plan.plan_code,
        "plan_name": plan.plan_name,
            "device_quantity": plan.device_quantity,
            "price": plan.price,
    }

    return format_response(
        status_code=200,
        message="Lấy thông tin chi tiết thành công",
        error=None,
        data=data_resp,
        path=request.url.path,
    )


@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    error_phrase = "Internal Error"
    if exc.status_code == 404:
        error_phrase = "Not Found"
    elif exc.status_code == 400:
        error_phrase = "Bad Request"

    return fastapi.responses.JSONResponse(
        status_code=exc.status_code,
        content=format_response(
            status_code=exc.status_code,
            message=exc.detail,
            error=error_phrase,
            data=None,
            path=request.url.path,
        ),
    )
