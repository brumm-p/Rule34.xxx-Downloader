import os
from fastapi import FastAPI, Request, Form, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from dotenv import load_dotenv
import shutil
from typing import Optional
from pathlib import Path

from app.services.r34 import Rule34API, download_file

load_dotenv()

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "very-secret"))

# Static files and templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
DOWNLOAD_DIR = Path(os.getenv("DOWNLOAD_DIR", "downloads"))
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/files", StaticFiles(directory=DOWNLOAD_DIR), name="files")

templates = Jinja2Templates(directory="app/templates")

# Auth helpers
def is_logged_in(request: Request):
    return request.session.get("authenticated", False)

def get_safe_path(base: Path, subpath: str) -> Path:
    # Resolve the path and ensure it's within the base directory
    safe_path = (base / subpath.lstrip("/")).resolve()
    if not str(safe_path).startswith(str(base.resolve())):
        return base.resolve()
    return safe_path

def login_required(request: Request):
    if not is_logged_in(request):
        raise HTTPException(
            status_code=status.HTTP_307_TEMPORARY_REDIRECT,
            headers={"Location": "/login"}
        )

# Routes
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    if not is_logged_in(request):
        return templates.TemplateResponse(request, "login.html", {"title": "File Manager"})
    return templates.TemplateResponse(request, "dashboard.html")

@app.get("/login", response_class=HTMLResponse)
async def login_get(request: Request):
    return templates.TemplateResponse(request, "login.html", {"title": "File Manager"})

@app.post("/login")
async def login_post(request: Request, username: str = Form(...), password: str = Form(...)):
    if username == os.getenv("WEB_USERNAME") and password == os.getenv("WEB_PASSWORD"):
        request.session["authenticated"] = True
        request.session["username"] = username
        return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(request, "login.html", {"title": "File Manager", "error": "Invalid credentials"})

@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login")

@app.get("/search")
async def search(request: Request, tags: str = "", pid: int = 0):
    if not is_logged_in(request):
        return RedirectResponse(url="/login")
    posts = await Rule34API.get_posts(tags, pid)
    return templates.TemplateResponse(request, "search.html", {"posts": posts, "tags": tags, "pid": pid})

@app.post("/download/bulk")
async def download_bulk(request: Request, tags: str = Form(...), limit: int = Form(100)):
    if not is_logged_in(request):
        return {"error": "Unauthorized"}

    posts = await Rule34API.get_posts(tags, limit=limit)
    count = 0
    for post in posts:
        url = post.get('file_url')
        if not url: continue

        id = post.get('id')
        ext = url[url.rfind('.'):]
        filename = f"{id}{ext}"

        # Determine folder
        meta_tags = {'high_res', 'digital_media', 'absurdres', 'animated', 'video'}
        post_tags = post.get('tags', '').split()
        folder = "unsorted"
        for tag in post_tags:
            if tag not in meta_tags:
                folder = tag
                break

        safe_folder = get_safe_path(DOWNLOAD_DIR, folder)
        path = safe_folder / filename

        if await download_file(url, str(path)):
            count += 1

    return {"success": True, "count": count}

@app.post("/download/single")
async def download_single(request: Request, url: str = Form(...), filename: str = Form(...), tags: str = Form(...)):
    if not is_logged_in(request):
        return {"error": "Unauthorized"}

    # Sanitize filename
    filename = Path(filename).name

    # Improved folder logic: find first tag that isn't common meta tag
    meta_tags = {'high_res', 'digital_media', 'absurdres', 'incredibly_absurdres', 'animated', 'video'}
    tag_list = tags.split()
    folder = "unsorted"
    for tag in tag_list:
        if tag not in meta_tags:
            folder = tag
            break

    safe_folder = get_safe_path(DOWNLOAD_DIR, folder)
    path = safe_folder / filename

    success = await download_file(url, str(path))
    return {"success": success, "path": str(path.relative_to(DOWNLOAD_DIR))}

@app.get("/gallery")
async def gallery(request: Request, subpath: str = ""):
    if not is_logged_in(request):
        return RedirectResponse(url="/login")

    current_path = get_safe_path(DOWNLOAD_DIR, subpath)
    if current_path == DOWNLOAD_DIR.resolve() and subpath != "":
        subpath = ""

    items = []
    if current_path.exists():
        for item in os.listdir(current_path):
            item_path = current_path / item
            is_dir = item_path.is_dir()
            items.append({
                "name": item,
                "is_dir": is_dir,
                "path": os.path.join(subpath, item)
            })

    parent = os.path.dirname(subpath) if subpath else None

    return templates.TemplateResponse(request, "gallery.html", {
        "items": sorted(items, key=lambda x: (not x['is_dir'], x['name'])),
        "subpath": subpath,
        "parent": parent
    })

@app.post("/upload")
async def upload_file_gallery(request: Request, file: UploadFile = File(...), subpath: str = Form("")):
    if not is_logged_in(request):
        return RedirectResponse(url="/login")

    target_dir = get_safe_path(DOWNLOAD_DIR, subpath)
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_filename = Path(file.filename).name
    with open(target_dir / safe_filename, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    return RedirectResponse(url=f"/gallery?subpath={subpath}", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/mkdir")
async def make_directory(request: Request, folder_name: str = Form(...), subpath: str = Form("")):
    if not is_logged_in(request):
        return RedirectResponse(url="/login")

    safe_folder_name = Path(folder_name).name
    target_dir = get_safe_path(DOWNLOAD_DIR, os.path.join(subpath, safe_folder_name))
    target_dir.mkdir(parents=True, exist_ok=True)

    return RedirectResponse(url=f"/gallery?subpath={subpath}", status_code=status.HTTP_303_SEE_OTHER)
