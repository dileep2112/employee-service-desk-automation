from datetime import date
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Base(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

EmpID = Field(pattern=r"^EMP\d{3,6}$")
Name = Field(min_length=2, max_length=80)
Priority = Literal["Low", "Medium", "High", "Critical"]

class TicketCreate(Base):
    employee_id: str = EmpID
    name: str = Name
    department: str = Name
    category: Literal["Network", "Hardware", "Software", "Access", "Other"]
    description: str = Field(min_length=5, max_length=1000)
    priority: Priority = "Medium"

class TicketUpdate(Base):
    status: Optional[Literal["Open", "In Progress", "Resolved", "Closed"]] = None
    priority: Optional[Priority] = None

class LeaveCreate(Base):
    employee_id: str = EmpID
    leave_type: Literal["Casual", "Sick", "Earned"]
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=500)

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date")
        if self.start_date.year != self.end_date.year:
            raise ValueError("submit a separate request for each calendar year")
        return self

class OnboardingCreate(Base):
    employee_id: str = EmpID
    name: str = Name
    department: str = Name

class OnboardingUpdate(Base):
    task: Literal["information", "documents", "equipment", "accounts", "orientation"]
    done: bool

class ChatRequest(Base):
    message: str = Field(min_length=1, max_length=1000)
    data: dict[str, str] = {}
