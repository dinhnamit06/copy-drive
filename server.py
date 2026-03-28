import os
import sys

# Fix Windows encoding: force UTF-8 for console output (Vietnamese chars)
os.environ["PYTHONUTF8"] = "1"
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

import threading
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import gdrive_auth
import drive_tool
import gdrive_fast_copy
import gdrive_cross_copy
import gdrive_sa
import universal_downloader
import gdrive_exporter

app = FastAPI(title="Google Drive Web Tool")

# Ensure static directory exists
os.makedirs("static", exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def read_root():
    return FileResponse("static/index.html")

# --- Models ---
class AuthRequest(BaseModel):
    pass

class CopyRequest(BaseModel):
    url: str
    threads: int = 15
    dest_folder_id: str = None
    use_sa: bool = False

class CrossCopyRequest(BaseModel):
    url: str
    threads: int = 15

class SAAddRequest(BaseModel):
    sa_text: str

class DownloadRequest(BaseModel):
    url: str
    output: str = "downloaded_file"
    threads: int = 16

class ListRequest(BaseModel):
    folder_id: str = None
    query: str = None

class ExportRequest(BaseModel):
    url: str
    sheet_name: str = None

# --- API Endpoints ---
@app.get("/api/auth/status")
def auth_status():
    has_token = os.path.exists('token.json')
    return {"authenticated": has_token}

@app.post("/api/auth/login")
def auth_login():
    try:
        # Xóa token cũ nếu có để force login lại
        if os.path.exists('token.json'):
            os.remove('token.json')
        service = gdrive_auth.authenticate_google_drive()
        if service:
            return {"status": "success", "message": "Xác thực thành công"}
        else:
            raise HTTPException(status_code=400, detail="Xác thực thất bại")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/auth/status-dual")
def auth_status_dual():
    return {
        "src_authenticated": os.path.exists('token_src.json'),
        "dest_authenticated": os.path.exists('token_dest.json')
    }

@app.post("/api/auth/login-src")
def auth_login_src():
    try:
        if os.path.exists('token_src.json'): os.remove('token_src.json')
        service = gdrive_auth.authenticate_google_drive(token_path='token_src.json')
        if service: return {"status": "success", "message": "Xác thực Tài khoản Nguồn THÀNH CÔNG!"}
        raise HTTPException(status_code=400, detail="Xác thực thất bại")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/auth/login-dest")
def auth_login_dest():
    try:
        if os.path.exists('token_dest.json'): os.remove('token_dest.json')
        service = gdrive_auth.authenticate_google_drive(token_path='token_dest.json')
        if service: return {"status": "success", "message": "Xác thực Tài khoản Đích THÀNH CÔNG!"}
        raise HTTPException(status_code=400, detail="Xác thực thất bại")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/drive/list")
def list_drive_files(req: ListRequest):
    try:
        service = gdrive_auth.authenticate_google_drive()
        if not service:
            raise HTTPException(status_code=401, detail="Chưa xác thực Google Drive")
        files = drive_tool.list_files(service, req.folder_id, req.query)
        # Limit to 100 for UI responsiveness, can be paginated later
        return {"status": "success", "files": files[:100], "total": len(files)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/drive/export-sheet")
def export_drive_to_sheet(req: ExportRequest):
    try:
        service = gdrive_auth.authenticate_google_drive()
        if not service:
            raise HTTPException(status_code=401, detail="Chưa xác thực Google Drive")
        
        # Gọi hàm xuất từ module mới
        sheet_url = gdrive_exporter.export_to_sheets(service, req.url, req.sheet_name)
        
        return {
            "status": "success", 
            "message": "Xuất Google Sheets thành công!", 
            "url": sheet_url
        }
    except Exception as e:
        print(f"Export error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/sa/status")
def get_sa_status():
    count = gdrive_sa.sa_manager.get_sa_count()
    return {"status": "success", "count": count}

import json
import uuid
import glob

@app.post("/api/sa/add")
def add_sa(req: SAAddRequest):
    text = req.sa_text.strip()
    added = 0
    os.makedirs('accounts', exist_ok=True)
    
    # Try parsing as JSON array
    try:
        data = json.loads(text)
        if isinstance(data, list):
            for item in data:
                with open(f"accounts/sa_{uuid.uuid4().hex[:8]}.json", "w") as f:
                    json.dump(item, f)
                added += 1
            gdrive_sa.sa_manager.refresh_sa_list()
            return {"status": "success", "message": f"Đã nhập thành công {added} SAs từ mảng JSON."}
        elif isinstance(data, dict):
            with open(f"accounts/sa_{uuid.uuid4().hex[:8]}.json", "w") as f:
                json.dump(data, f)
            gdrive_sa.sa_manager.refresh_sa_list()
            return {"status": "success", "message": "Đã nhập thành công 1 SA."}
    except:
        pass

    # Try parsing line by line
    for line in text.split('\n'):
        line = line.strip()
        if not line: continue
        try:
            data = json.loads(line)
            if isinstance(data, dict):
                with open(f"accounts/sa_{uuid.uuid4().hex[:8]}.json", "w") as f:
                    json.dump(data, f)
                added += 1
        except:
            continue
            
    if added > 0:
        gdrive_sa.sa_manager.refresh_sa_list()
        return {"status": "success", "message": f"Đã tách và nhập thành công {added} SAs."}
    else:
        raise HTTPException(status_code=400, detail="Không tìm thấy định dạng JSON hợp lệ.")

@app.post("/api/sa/clear")
def clear_sa():
    files = glob.glob("accounts/*.json")
    for f in files: os.remove(f)
    gdrive_sa.sa_manager.refresh_sa_list()
    return {"status": "success", "message": "Đã xoá toàn bộ SAs khỏi thư viện."}

def run_gdrive_copy(url, threads, dest_folder_id, use_sa):
    try:
        gdrive_fast_copy.start_copy(url, max_threads=threads, dest_folder_id=dest_folder_id, use_sa=use_sa)
    except Exception as e:
        print(f"Copy task failed: {e}")

@app.post("/api/drive/copy-fast")
def drive_copy_fast(req: CopyRequest, background_tasks: BackgroundTasks):
    try:
        # Run in background to not block the API response
        background_tasks.add_task(run_gdrive_copy, req.url, req.threads, req.dest_folder_id, req.use_sa)
        return {"status": "success", "message": f"Đã bắt đầu tiến trình copy (URL: {req.url}). Vui lòng xem tiến độ trên cửa sổ Terminal."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def run_cross_copy(url, threads):
    try:
        gdrive_cross_copy.start_cross_copy(url, max_threads=threads)
    except Exception as e:
        print(f"Cross Copy task failed: {e}")

@app.post("/api/drive/copy-cross")
def drive_copy_cross(req: CrossCopyRequest, background_tasks: BackgroundTasks):
    try:
        if not os.path.exists('token_src.json') or not os.path.exists('token_dest.json'):
            raise HTTPException(status_code=400, detail="Bạn phải đăng nhập cả 2 tài khoản Nguồn và Đích trước!")
            
        background_tasks.add_task(run_cross_copy, req.url, req.threads)
        return {"status": "success", "message": "Đã bắt đầu chuỗi Cross-Copy tự động! Vui lòng xem tiến trình trên Terminal."}
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def run_universal_download(url, output, threads):
    try:
        downloader = universal_downloader.FastChunkDownloader(url, output, num_threads=threads)
        downloader.download()
    except Exception as e:
        print(f"Download task failed: {e}")

@app.post("/api/download/universal")
def download_universal(req: DownloadRequest, background_tasks: BackgroundTasks):
    try:
        background_tasks.add_task(run_universal_download, req.url, req.output, req.threads)
        return {"status": "success", "message": f"Đã bắt đầu tải file (URL: {req.url}). Vui lòng xem tiến độ trên cửa sổ Terminal."}
    except Exception as e:
         raise HTTPException(status_code=500, detail=str(e))
