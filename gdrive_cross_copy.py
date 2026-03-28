import os
import gdrive_auth
import gdrive_fast_copy
import time
from rich.console import Console

console = Console()

def get_email(service):
    about = service.about().get(fields="user").execute()
    return about['user']['emailAddress']

def start_cross_copy(url, max_threads=15, token_src='token_src.json', token_dest='token_dest.json'):
    # 1. Auth Source and Dest
    src_service = gdrive_auth.authenticate_google_drive(token_path=token_src)
    dest_service = gdrive_auth.authenticate_google_drive(token_path=token_dest)
    
    if not src_service or not dest_service:
        raise ValueError("Chưa xác thực đủ 2 tài khoản Nguồn và Đích.")
        
    dest_email = get_email(dest_service)
    console.print(f"[cyan]Đã nhận diện Tài khoản Đích: {dest_email}[/cyan]")
    
    # 2. Source copies the restricted item to its own Drive
    console.print("[yellow]BƯỚC 1: Tài khoản Nguồn đang Copy mồi vào Drive...[/yellow]")
    temp_id = gdrive_fast_copy.start_copy(url, max_threads=max_threads, token_path=token_src)
    if not temp_id:
        raise ValueError("Lỗi khi tạo bản Copy tại tài khoản Nguồn.")
        
    try:
        # 3. Share the temp copy with Dest Email
        console.print(f"[yellow]BƯỚC 2: Share quyền truy cập cho {dest_email}...[/yellow]")
        src_service.permissions().create(
            fileId=temp_id,
            body={'type': 'user', 'role': 'writer', 'emailAddress': dest_email},
            fields='id'
        ).execute()
        
        # 4. Dest copies the shared folder into its own Drive
        console.print("[yellow]BƯỚC 3: Tài khoản Đích đang hút dữ liệu về chính nó...[/yellow]")
        # Wait a bit for permission to propagate
        time.sleep(3)
        final_id = gdrive_fast_copy.start_copy(temp_id, max_threads=max_threads, token_path=token_dest)
        
        console.print("[bold green]HOÀN TẤT CROSS-COPY! Đã chuyển file thành công sang tài khoản 2.[/bold green]")
        return final_id
        
    finally:
        # 5. Clean up Source temp copy
        console.print("[dim]Đang dọn dẹp file nháp tại tài khoản Nguồn...[/dim]")
        try:
            src_service.files().delete(fileId=temp_id).execute()
            console.print("[dim]Dọn dẹp thành công.[/dim]")
        except Exception as e:
            console.print(f"[red]Lỗi dọn rác: {e}[/red]")
