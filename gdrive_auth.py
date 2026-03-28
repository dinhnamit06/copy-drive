import os
import os.path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from rich.console import Console

console = Console()

# Quyền đọc, ghi tất cả các file trên Drive cá nhân và Google Sheets
SCOPES = [
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/spreadsheets'
]

def authenticate_google_drive(credentials_path='credentials.json', token_path='token.json'):
    """
    Xác thực Google Drive và trả về resource service để thực thi các lệnh API.
    Sẽ mở trình duyệt để bạn login nếu chưa có file token.json.
    """
    creds = None
    # Token lưu sau lần đăng nhập đầu tiên
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        
    # Nếu chưa có xác thực hoặc token hết hạn, mở Popup đăng nhập
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                console.print("[yellow]Đang làm mới Token cũ...[/yellow]")
                creds.refresh(Request())
            except Exception as e:
                console.print(f"[red]Lỗi làm mới Token: {e}. Sẽ yêu cầu xác thực lại...[/red]")
                creds = None
                
        if not creds:
            if not os.path.exists(credentials_path):
                console.print("[red][LỖI] Không tìm thấy file `credentials.json`.[/red]")
                console.print("[yellow]Hướng dẫn lấy credentials.json:[/yellow]")
                console.print("  1. Lên https://console.cloud.google.com/")
                console.print("  2. Tạo Project, kích hoạt 'Google Drive API' trong thư viện API.")
                console.print("  3. Vào 'Credentials', tạo OAuth client ID (loại Desktop app).")
                console.print("  4. Tải file JSON về và đổi tên thành 'credentials.json' để cùng thư mục gốc.")
                return None

            console.print("[green]Đang khởi tạo cửa sổ xác thực qua trình duyệt...[/green]")
            flow = InstalledAppFlow.from_client_secrets_file(
                credentials_path, SCOPES)
            creds = flow.run_local_server(port=0)
            
        # Lưu token lại cho những lần sau
        with open(token_path, 'w') as token:
            token.write(creds.to_json())
            console.print("[green]Đã lưu token thành công vào `token.json`![/green]")

    try:
        service = build('drive', 'v3', credentials=creds)
        console.print("[bold green]Xác thực Google Drive API thành công![/bold green]")
        return service
    except Exception as error:
        console.print(f"[red]Đã có lỗi xảy ra khởi tạo dịch vụ Google Drive: {error}[/red]")
        return None

if __name__ == '__main__':
    service = authenticate_google_drive()
    if service:
        # Test request đơn giản: lấy danh sách các tệp trên root
        results = service.files().list(
            pageSize=5, fields="nextPageToken, files(id, name)").execute()
        items = results.get('files', [])

        if not items:
            print('Không tìm thấy tệp nào trong Drive.')
        else:
            print('Thử nghiệm gọi API thành công! Các tệp gần đây:')
            for item in items:
                print(u'{0} ({1})'.format(item['name'], item['id']))
