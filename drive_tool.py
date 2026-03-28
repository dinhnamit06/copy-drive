import os
import io
import json
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

# Yêu cầu quyền truy cập đầy đủ vào Drive và Google Sheets
SCOPES = [
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/spreadsheets'
]

def authenticate():
    """Xác thực và tạo Google Drive API Service"""
    creds = None
    # Load token nếu đã đăng nhập trước đó
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    
    # Nếu chưa có/token hỏng hoặc hết hạn, yêu cầu tạo mới
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'):
                print("-" * 50)
                print("LỖI: Không tìm thấy file 'credentials.json'.")
                print("HƯỚNG DẪN:")
                print("1. Vào Google Cloud Console: https://console.cloud.google.com/")
                print("2. Tạo Project mới, tìm và Bật (Enable) 'Google Drive API'.")
                print("3. Cấu hình 'OAuth consent screen' dạng External.")
                print("4. Vào 'Credentials' -> 'Create credentials' -> 'OAuth client ID' -> Chọn 'Desktop app'.")
                print("5. Tải file JSON về máy, đổi tên thành 'credentials.json' và để CÙNG THƯ MỤC này.")
                print("-" * 50)
                exit(1)
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Lưu token lại cho những lần chạy sau
        with open('token.json', 'w') as token:
            token.write(creds.to_json())

    return build('drive', 'v3', credentials=creds)

def list_files(service, folder_id=None, query=None):
    """Lấy danh sách file (hỗ trợ phân trang không giới hạn)"""
    files = []
    page_token = None
    
    q = "trashed = false"
    if folder_id:
        q += f" and '{folder_id}' in parents"
    if query:
        q += f" and {query}"

    print("\n[Đang lấy danh sách file...]")
    while True:
        try:
            results = service.files().list(
                q=q,
                pageSize=1000, # Lấy 1000 file mỗi lần request
                fields="nextPageToken, files(id, name, mimeType, size)",
                pageToken=page_token,
                supportsAllDrives=True,
                includeItemsFromAllDrives=True
            ).execute()
            
            items = results.get('files', [])
            files.extend(items)
            print(f"-> Đã lấy được: {len(files)} file...")
            
            page_token = results.get('nextPageToken')
            if not page_token:
                break
        except Exception as e:
            print(f"Lỗi khi lấy danh sách file: {e}")
            break
            
    return files

def download_file(service, file_id, file_name, destination_folder="downloads"):
    """Tải file về máy tính cá nhân"""
    if not os.path.exists(destination_folder):
        os.makedirs(destination_folder)
        
    # Xử lý các file có ký tự đặc biệt không được tạo trên Windows
    safe_name = "".join([c for c in file_name if c.isalpha() or c.isdigit() or c in (' ', '.', '-', '_')]).rstrip()
    file_path = os.path.join(destination_folder, safe_name)
    
    print(f"\n[DOWNLOAD] {file_name}")
    
    try:
        request = service.files().get_media(fileId=file_id)
        fh = io.FileIO(file_path, 'wb')
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while done is False:
            status, done = downloader.next_chunk()
            if status:
                print(f"\rTiến độ: {int(status.progress() * 100)}%", end="")
        print(f"\n=> Tải thành công -> {file_path}")
        return True
    except Exception as e:
        print(f"\n=> Lỗi khi tải {file_name}: {e}")
        if "fileNotDownloadable" in str(e):
            print("=> CẢNH BÁO: Đây là định dạng Google Workspace (Docs/Sheets...), không thể tải theo cách thông thường, cần dùng tính năng export.")
        return False

def copy_to_my_drive(service, file_id, file_name, target_folder_id=None):
    """Copy file thẳng vào Drive của mình (không qua băng thông tải về máy)"""
    print(f"\n[COPY] Đang copy file '{file_name}' sang Drive của bạn...")
    body = {'name': file_name}
    if target_folder_id:
        body['parents'] = [target_folder_id]
        
    try:
        copied_file = service.files().copy(
            fileId=file_id,
            body=body,
            supportsAllDrives=True
        ).execute()
        print(f"=> Copy thành công! File ID mới: {copied_file.get('id')}")
        return copied_file.get('id')
    except Exception as e:
        print(f"=> Lỗi khi copy file: {e}")
        return None

def main():
    print("Khởi tạo kết nối với Google API...")
    service = authenticate()
    print("=> Hợp lệ! Đã kết nối thành công.")
    
    while True:
        print("\n" + "="*50)
        print("     TOOL LẤY FILE / DOWNLOAD GOOGLE DRIVE CỦA BẠN     ")
        print("="*50)
        print("1. Lấy danh sách toàn bộ file")
        print("2. TẢI toàn bộ file trong 1 Folder về MÁY TÍNH")
        print("3. COPY file trong 1 Folder sang DRIVE KHÁC (Drive của mình)")
        print("4. Thoát")
        
        choice = input("\nChọn thao tác (1-4): ")
        
        if choice == '1':
            folder_id = input("Nhập URL hoặc ID của Folder nguồn (hoặc Enter để tìm toàn bộ ổ): ").strip()
            # Xử lý trích xuất ID nếu user nhập nguyên cả link
            if "drive.google.com" in folder_id and "id=" in folder_id:
                folder_id = folder_id.split("id=")[1].split("&")[0]
            elif "drive.google.com" in folder_id and "/folders/" in folder_id:
                folder_id = folder_id.split("/folders/")[1].split("?")[0]
                
            files = list_files(service, folder_id if folder_id else None)
            print("-" * 40)
            for i, f in enumerate(files[:50]):
                print(f"[{i+1}] {f.get('name')} | ID: {f.get('id')}")
            if len(files) > 50:
                print(f"... và {len(files)-50} file khác (tổng cộng {len(files)} file).")
                
        elif choice == '2':
            folder_id = input("Nhập ID của Thư mục cần tải (hoặc Link thư mục): ").strip()
            if "drive.google.com" in folder_id:
                if "id=" in folder_id:
                    folder_id = folder_id.split("id=")[1].split("&")[0]
                elif "/folders/" in folder_id:
                    folder_id = folder_id.split("/folders/")[1].split("?")[0]
                    
            dest_folder = input("Nhập tên thư mục trên máy tính lưu file (mặc định: 'downloads'): ").strip()
            if not dest_folder: dest_folder = "downloads"
            
            # Lọc bỏ các mục là folder con (do API download trực tiếp chỉ hỗ trợ file)
            files = list_files(service, folder_id, query="mimeType != 'application/vnd.google-apps.folder'")
            print(f"\nBắt đầu tải {len(files)} file không giới hạn...")
            for f in files:
                download_file(service, f.get('id'), f.get('name'), dest_folder)
                
        elif choice == '3':
            source_folder_id = input("Nhập ID của Thư mục nguồn (hoặc Link thư mục): ").strip()
            if "drive.google.com" in source_folder_id:
                if "id=" in source_folder_id:
                    source_folder_id = source_folder_id.split("id=")[1].split("&")[0]
                elif "/folders/" in source_folder_id:
                    source_folder_id = source_folder_id.split("/folders/")[1].split("?")[0]
                    
            target_folder_id = input("Nhập ID của Thư mục đích trên Drive CỦA BẠN (Enter để lưu thẳng ở gốc My Drive): ").strip()
            if "drive.google.com" in target_folder_id:
                if "id=" in target_folder_id:
                    target_folder_id = target_folder_id.split("id=")[1].split("&")[0]
                elif "/folders/" in target_folder_id:
                    target_folder_id = target_folder_id.split("/folders/")[1].split("?")[0]
            
            files = list_files(service, source_folder_id, query="mimeType != 'application/vnd.google-apps.folder'")
            print(f"\nBắt đầu Copy {len(files)} file sang ổ Drive mới của bạn...")
            for f in files:
                copy_to_my_drive(service, f.get('id'), f.get('name'), target_folder_id if target_folder_id else None)
                
        elif choice == '4':
            print("Tạm biệt!")
            break
        else:
            print("Lựa chọn không hợp lệ, vui lòng chọn lại!")

if __name__ == '__main__':
    main()
