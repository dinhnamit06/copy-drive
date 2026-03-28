import re
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.table import Table
import gdrive_auth
import gdrive_sa
import threading
import time
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

thread_local = threading.local()

def get_thread_safe_service(token_path='token.json'):
    # Cache under the token_path key to allow both tokens
    if not hasattr(thread_local, "services"):
        thread_local.services = {}
    if token_path not in thread_local.services:
        creds = Credentials.from_authorized_user_file(token_path, ['https://www.googleapis.com/auth/drive'])
        thread_local.services[token_path] = build('drive', 'v3', credentials=creds)
    return thread_local.services[token_path]
console = Console()

# Bảng regex để bóc tách ID từ nhiều dạng link Google Drive phổ biến
GDRIVE_REGEXES = [
    r'drive\.google\.com/file/d/([^/]+)',
    r'drive\.google\.com/open\?id=([^&]+)',
    r'drive\.google\.com/uc\?id=([^&]+)',
    r'drive\.google\.com/drive/folders/([^/?]+)'
]

def extract_file_id(url):
    for regex in GDRIVE_REGEXES:
        match = re.search(regex, url)
        if match:
            return match.group(1)
    # Nếu URL không chứa URL google drive chuẩn, có thể user truyền trực tiếp file ID
    if len(url) > 15 and " " not in url and "/" not in url:
        return url
    return None

def get_file_metadata(service, file_id):
    try:
        file = service.files().get(
            fileId=file_id, 
            fields="id, name, mimeType, size",
            supportsAllDrives=True
        ).execute()
        return file
    except Exception as e:
        console.print(f"[red]Lỗi lấy metadata tải {file_id}: {e}[/red]")
        return None

def create_folder(service, folder_name, parent_id=None):
    file_metadata = {
        'name': folder_name,
        'mimeType': 'application/vnd.google-apps.folder'
    }
    if parent_id:
        file_metadata['parents'] = [parent_id]

    try:
        folder = service.files().create(
            body=file_metadata, 
            fields='id',
            supportsAllDrives=True
        ).execute()
        return folder.get('id')
    except Exception as e:
        console.print(f"[red]Lỗi tạo thư mục {folder_name}: {e}[/red]")
        return None

def get_folder_contents(service, folder_id):
    query = f"'{folder_id}' in parents and trashed = false"
    items = []
    page_token = None
    try:
        while True:
            response = service.files().list(
                q=query,
                spaces='drive',
                fields='nextPageToken, files(id, name, mimeType)',
                pageToken=page_token,
                supportsAllDrives=True,
                includeItemsFromAllDrives=True
            ).execute()
            items.extend(response.get('files', []))
            page_token = response.get('nextPageToken', None)
            if page_token is None:
                break
        return items
    except Exception as e:
        console.print(f"[red]Lỗi đọc thư mục {folder_id}: {e}[/red]")
        return []

def copy_single_file(service_ignored, file_id, new_name, parent_id=None, token_path='token.json', use_sa=False):
    body = {'name': new_name}
    if parent_id:
        body['parents'] = [parent_id]
        
    for attempt in range(3):
        # Mấu chốt Limit Bypass: Tự động đổi SA ở mỗi vòng lặp (nếu lỗi Quota/Rate Limit sẽ tự lấy SA mới)
        service = None
        if use_sa:
            service = gdrive_sa.sa_manager.get_next_service()
            
        # Fallback về token cá nhân nếu SA trống hoặc không kích hoạt
        if not service:
            service = get_thread_safe_service(token_path)
            
        try:
            copied_file = service.files().copy(
                fileId=file_id,
                body=body,
                supportsAllDrives=True
            ).execute()
            return copied_file.get('id')
        except Exception as e:
            if attempt < 2:
                time.sleep(2)  # Mạng lỗi hoặc Limit thì chờ rồi luân chuyển SA
            else:
                console.print(f"[red]Lỗi copy file {new_name} ({file_id}) sau 3 lần thử: {e}[/red]")
                return None

def recursive_copy_folder(service, source_folder_id, dest_parent_id, progress, task_id, thread_pool, all_futures, token_path='token.json', use_sa=False):
    items = get_folder_contents(service, source_folder_id)
    
    # Progress: add items to total
    progress.update(task_id, total=progress.tasks[task_id].total + len(items))
    
    for item in items:
        if item['mimeType'] == 'application/vnd.google-apps.folder':
            # Create subfolder in destination
            new_folder_id = create_folder(service, item['name'], dest_parent_id)
            if new_folder_id:
                recursive_copy_folder(service, item['id'], new_folder_id, progress, task_id, thread_pool, all_futures, token_path, use_sa)
        else:
            # File -> Submit to thread pool
            future = thread_pool.submit(copy_single_file, service, item['id'], item['name'], dest_parent_id, token_path, use_sa)
            
            # Using callback to update progress asynchronously
            def file_done(f, p=progress, t=task_id):
                p.update(t, advance=1)
                try:
                    f.result()
                except:
                    pass
            future.add_done_callback(file_done)
            all_futures.append(future)

def start_copy(url, max_threads=10, dest_folder_id=None, token_path='token.json', use_sa=False):
    service = gdrive_auth.authenticate_google_drive(token_path=token_path)
    if not service:
        console.print("[red]Không thể xác thực Google Drive![/red]")
        raise ValueError("Không thể xác thực Google Drive!")
        
    file_id = extract_file_id(url)
    if not file_id:
        console.print("[red]Đường link hoặc File ID cung cấp không hợp lệ![/red]")
        raise ValueError("Đường link hoặc File ID cung cấp không hợp lệ!")
        
    console.print(f"[cyan]Đang trích xuất thông tin Google Drive ID: {file_id}...[/cyan]")
    meta = get_file_metadata(service, file_id)
    if not meta:
        raise ValueError(f"Không lấy được thông tin file. File ID: {file_id}. Có thể bạn chưa có quyền truy cập.")
        
    console.print(f"[green]Đã tìm thấy: {meta['name']} (Type: {'Thư mục' if meta['mimeType'] == 'application/vnd.google-apps.folder' else 'Tệp tin'})[/green]")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        
        task_id = progress.add_task("[bold blue]Đang Copy Dữ Liệu...", total=0)
        
        # Multithreading Pool
        with ThreadPoolExecutor(max_workers=max_threads) as thread_pool:
            if meta['mimeType'] == 'application/vnd.google-apps.folder':
                # Bắt đầu copy folder
                dest_root = create_folder(service, f"[Copy] {meta['name']}", parent_id=dest_folder_id)
                all_futures = []
                recursive_copy_folder(service, file_id, dest_root, progress, task_id, thread_pool, all_futures, token_path, use_sa)
                
                # Wait for all async files to complete globally
                for f in as_completed(all_futures):
                    pass
                    
                console.print(f"\n[bold green]Hoàn tất copy thư mục! Thư mục mới của bạn tên là: [Copy] {meta['name']}[/bold green]")
                return dest_root
            else:
                progress.update(task_id, total=1)
                new_id = copy_single_file(service, file_id, f"[Copy] {meta['name']}", parent_id=dest_folder_id, token_path=token_path, use_sa=use_sa)
                progress.update(task_id, advance=1)
                if new_id:
                     console.print(f"\n[bold green]Hoàn tất copy tệp tin! Tệp mới có ID là: {new_id}[/bold green]")
                return new_id

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Google Drive Server-Side Fast Copier")
    parser.add_argument("url", help="URL hoặc Folder/File ID được chia sẻ từ Google Drive")
    parser.add_argument("-t", "--threads", type=int, default=15, help="Số luồng copy đồng thời (mặc định 15)")
    
    args = parser.parse_args()
    try:
        start_copy(args.url, max_threads=args.threads)
    except KeyboardInterrupt:
        console.print("[yellow]\nĐã hủy quá trình copy bởi người dùng![/yellow]")
        sys.exit(0)
