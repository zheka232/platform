from fastapi import FastAPI, Request as FastAPIRequest, Depends, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from passlib.context import CryptContext

from app.database import engine, get_db, Base
from app import models

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Платформа")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="app/templates")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

@app.get("/", response_class=HTMLResponse)
def index(request: FastAPIRequest):
    return templates.TemplateResponse(request, "index.html")

@app.get("/register/customer", response_class=HTMLResponse)
def register_customer_form(request: FastAPIRequest):
    return templates.TemplateResponse(request, "register_customer.html")

@app.post("/register/customer")
def register_customer(
    request: FastAPIRequest,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    existing = db.query(models.User).filter(models.User.email == email).first()
    if existing:
        return templates.TemplateResponse(request, "register_customer.html", {"error": "Этот email уже зарегистрирован"})
    user = models.User(role="customer", name=name, email=email, password_hash=pwd_context.hash(password))
    db.add(user)
    db.commit()
    return RedirectResponse(url="/", status_code=303)

@app.get("/register/executor", response_class=HTMLResponse)
def register_executor_form(request: FastAPIRequest):
    return templates.TemplateResponse(request, "register_executor.html")

@app.post("/register/executor")
def register_executor(
    request: FastAPIRequest,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    university: str = Form(""),
    course: int = Form(0),
    skills: str = Form(""),
    portfolio_url: str = Form(""),
    bio: str = Form(""),
    db: Session = Depends(get_db),
):
    existing = db.query(models.User).filter(models.User.email == email).first()
    if existing:
        return templates.TemplateResponse(request, "register_executor.html", {"error": "Этот email уже зарегистрирован"})
    user = models.User(role="executor", name=name, email=email, password_hash=pwd_context.hash(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    profile = models.ExecutorProfile(user_id=user.id, university=university, course=course if course > 0 else None, skills=skills, portfolio_url=portfolio_url, bio=bio)
    db.add(profile)
    db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.get("/request/new", response_class=HTMLResponse)
def request_form(request: FastAPIRequest):
    return templates.TemplateResponse(request, "request_form.html")


@app.post("/request/new")
def create_request(
    request: FastAPIRequest,
    description: str = Form(...),
    budget: str = Form(""),
    db: Session = Depends(get_db),
):
    customer = db.query(models.User).filter(models.User.role == "customer").first()
    if not customer:
        return templates.TemplateResponse(
            request,
            "request_form.html",
            {"error": "Сначала зарегистрируйтесь как заказчик"},
        )
    new_request = models.Request(
        customer_id=customer.id,
        description=description,
        budget=budget,
    )
    db.add(new_request)
    db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.get("/admin/requests", response_class=HTMLResponse)
def admin_requests(request: FastAPIRequest, db: Session = Depends(get_db)):
    reqs = db.query(models.Request).order_by(models.Request.created_at.desc()).all()
    return templates.TemplateResponse(request, "admin_requests.html", {"requests": reqs})


@app.get("/admin/requests/{request_id}", response_class=HTMLResponse)
def admin_request_detail(request_id: int, request: FastAPIRequest, db: Session = Depends(get_db)):
    req = db.query(models.Request).filter(models.Request.id == request_id).first()
    if not req:
        return RedirectResponse(url="/admin/requests", status_code=303)
    executors = db.query(models.User).filter(models.User.role == "executor").all()
    return templates.TemplateResponse(request, "admin_request_detail.html", {"req": req, "executors": executors})


@app.get("/executors", response_class=HTMLResponse)
def executors_list(request: FastAPIRequest, db: Session = Depends(get_db)):
    executors = db.query(models.User).filter(models.User.role == "executor").all()
    return templates.TemplateResponse(request, "executors.html", {"executors": executors})


@app.post("/admin/requests/{request_id}/assign")
def assign_executor(
    request_id: int,
    executor_id: int = Form(...),
    db: Session = Depends(get_db),
):
    req = db.query(models.Request).filter(models.Request.id == request_id).first()
    if req:
        req.assigned_executor_id = executor_id
        req.status = "in_progress"
        db.commit()
    return RedirectResponse(url=f"/admin/requests/{request_id}", status_code=303)


@app.get("/my-tasks", response_class=HTMLResponse)
def my_tasks(request: FastAPIRequest, db: Session = Depends(get_db)):
    executor = db.query(models.User).filter(models.User.role == "executor").first()
    if not executor:
        return templates.TemplateResponse(request, "my_tasks.html", {"tasks": [], "executor": None})
    tasks = db.query(models.Request).filter(models.Request.assigned_executor_id == executor.id).all()
    return templates.TemplateResponse(request, "my_tasks.html", {"tasks": tasks, "executor": executor})
