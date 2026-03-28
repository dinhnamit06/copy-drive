import os
import re
from googleapiclient.discovery import build
import gdrive_auth

def extract_id(url):
    """Trích xuất ID từ URL Google Drive"""
    if not url: return None
    if "id=" in url:
        return url.split("id=")[1].split("&")[0]
    elif "/folders/" in url:
        return url.split("/folders/")[1].split("?")[0]
    elif "/file/d/" in url:
        return url.split("/file/d/")[1].split("/")[0]
    return url

def natural_sort_key(s):
    """Key để sắp xếp tự nhiên (1, 2, 10 instead of 1, 10, 2)"""
    return [int(text) if text.isdigit() else text.lower()
            for text in re.split(r'(\d+)', s)]

def get_mime_type_label(mime_type):
    """Chuyển đổi mimeType sang nhãn dễ hiểu"""
    if mime_type == 'application/vnd.google-apps.folder':
        return 'Thư mục'
    if 'video' in mime_type:
        return 'Video'
    if 'image' in mime_type:
        return 'Hình ảnh'
    if 'pdf' in mime_type:
        return 'PDF'
    if 'spreadsheet' in mime_type or 'excel' in mime_type:
        return 'Excel/Sheet'
    if 'presentation' in mime_type or 'powerpoint' in mime_type:
        return 'PowerPoint'
    if 'document' in mime_type or 'word' in mime_type:
        return 'Word/Doc'
    if 'zip' in mime_type or 'rar' in mime_type:
        return 'Nén (Zip/Rar)'
    return 'Tệp tin'

def get_folder_items(service, folder_id):
    """Lấy toàn bộ items trong 1 folder, có sắp xếp tự nhiên"""
    query = f"'{folder_id}' in parents and trashed = false"
    items = []
    page_token = None
    while True:
        response = service.files().list(
            q=query,
            fields="nextPageToken, files(id, name, mimeType, webViewLink)",
            pageToken=page_token,
            supportsAllDrives=True,
            includeItemsFromAllDrives=True
        ).execute()
        items.extend(response.get('files', []))
        page_token = response.get('nextPageToken')
        if not page_token:
            break
    
    items.sort(key=lambda x: natural_sort_key(x['name']))
    return items

def traverse_recursive(service, folder_id, current_path, results):
    """Hàm đệ quy để quét sâu vào bên trong"""
    items = get_folder_items(service, folder_id)
    
    for item in items:
        name = item['name']
        mime_type = item['mimeType']
        view_link = item.get('webViewLink', '')
        
        results.append({
            'path': current_path,
            'name': name,
            'type': get_mime_type_label(mime_type),
            'link': view_link
        })
        
        if mime_type == 'application/vnd.google-apps.folder':
            traverse_recursive(service, item['id'], f"{current_path} > {name}", results)

def add_sheet(sheets_service, spreadsheet_id, title):
    """Thêm một tab mới vào Spreadsheet"""
    request = {
        'addSheet': {
            'properties': {
                'title': title
            }
        }
    }
    response = sheets_service.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={'requests': [request]}
    ).execute()
    return response['replies'][0]['addSheet']['properties']['sheetId']

def format_sheet(sheets_service, spreadsheet_id, sheet_id, row_count):
    """Định dạng 1 sheet cụ thể"""
    requests = [
        {
            'updateSheetProperties': {
                'properties': {'sheetId': sheet_id, 'gridProperties': {'frozenRowCount': 1}},
                'fields': 'gridProperties.frozenRowCount'
            }
        },
        {
            'repeatCell': {
                'range': {'sheetId': sheet_id, 'startRowIndex': 0, 'endRowIndex': 1},
                'cell': {
                    'userEnteredFormat': {
                        'backgroundColor': {'red': 0.15, 'green': 0.45, 'blue': 0.75},
                        'horizontalAlignment': 'CENTER',
                        'textFormat': {'foregroundColor': {'red': 1.0, 'green': 1.0, 'blue': 1.0}, 'bold': True}
                    }
                },
                'fields': 'userEnteredFormat(backgroundColor,textFormat,horizontalAlignment)'
            }
        },
        {
            'updateBorders': {
                'range': {'sheetId': sheet_id, 'startRowIndex': 0, 'endRowIndex': row_count, 'startColumnIndex': 0, 'endColumnIndex': 4},
                'innerHorizontal': {'style': 'SOLID', 'color': {'red': 0.8, 'green': 0.8, 'blue': 0.8}},
                'innerVertical': {'style': 'SOLID', 'color': {'red': 0.8, 'green': 0.8, 'blue': 0.8}},
                'top': {'style': 'SOLID'}, 'bottom': {'style': 'SOLID'}, 'left': {'style': 'SOLID'}, 'right': {'style': 'SOLID'}
            }
        }
    ]
    sheets_service.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body={'requests': requests}).execute()

def write_sheet_data(sheets_service, spreadsheet_id, sheet_name, data):
    """Ghi dữ liệu vào 1 sheet cụ thể"""
    header = ["Lộ trình / Module", "Tên Bài học", "Loại", "Link học"]
    values = [header]
    for item in data:
        values.append([item['path'], item['name'], item['type'], item['link']])
    
    body = {'values': values}
    sheets_service.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=f"'{sheet_name}'!A1",
        valueInputOption="RAW",
        body=body
    ).execute()
    return len(values)

def export_to_sheets(drive_service, folder_id, custom_title=None):
    """Hàm chính: Mỗi folder con cấp 1 là 1 sheet"""
    id_clean = extract_id(folder_id)
    folder_meta = drive_service.files().get(fileId=id_clean, fields="name", supportsAllDrives=True).execute()
    root_name = folder_meta.get('name', 'Course')
    
    # 1. Tạo Spreadsheet
    title = custom_title if custom_title else f"Lộ trình - {root_name}"
    sheets_service = build('sheets', 'v4', credentials=drive_service._http.credentials)
    spreadsheet = sheets_service.spreadsheets().create(body={'properties': {'title': title}}).execute()
    spreadsheet_id = spreadsheet.get('spreadsheetId')
    
    # Lấy danh mục cấp 1
    top_items = get_folder_items(drive_service, id_clean)
    
    # 2. Xử lý từng mục cấp 1
    used_sheet_names = set()
    first_sheet_used = False
    
    # Tách files lẻ và folders
    sub_folders = [i for i in top_items if i['mimeType'] == 'application/vnd.google-apps.folder']
    root_files = [i for i in top_items if i['mimeType'] != 'application/vnd.google-apps.folder']
    
    # Xử lý các folder (mỗi folder 1 sheet)
    for folder in sub_folders:
        base_name = folder['name'][:30]
        sheet_name = base_name
        counter = 1
        while sheet_name.lower() in used_sheet_names:
            sheet_name = f"{base_name[:25]}_{counter}"
            counter += 1
        used_sheet_names.add(sheet_name.lower())

        if not first_sheet_used:
            # Đổi tên Sheet1
            sheets_service.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body={
                'requests': [{'updateSheetProperties': {'properties': {'sheetId': 0, 'title': sheet_name}, 'fields': 'title'}}]
            }).execute()
            sheet_id = 0
            first_sheet_used = True
        else:
            sheet_id = add_sheet(sheets_service, spreadsheet_id, sheet_name)
            
        # Quét nội dung trong folder này
        results = []
        traverse_recursive(drive_service, folder['id'], sheet_name, results)
        
        # Ghi dữ liệu
        row_count = write_sheet_data(sheets_service, spreadsheet_id, sheet_name, results)
        format_sheet(sheets_service, spreadsheet_id, sheet_id, row_count)

    # Xử lý các file lẻ ở root (nếu có)
    if root_files:
        sheet_name = "Chung (Nội dung khác)"
        if not first_sheet_used:
            sheets_service.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body={
                'requests': [{'updateSheetProperties': {'properties': {'sheetId': 0, 'title': sheet_name}, 'fields': 'title'}}]
            }).execute()
            sheet_id = 0
            first_sheet_used = True
        else:
            sheet_id = add_sheet(sheets_service, spreadsheet_id, sheet_name)
            
        results = []
        for f in root_files:
            results.append({
                'path': root_name,
                'name': f['name'],
                'type': get_mime_type_label(f['mimeType']),
                'link': f.get('webViewLink', '')
            })
        
        row_count = write_sheet_data(sheets_service, spreadsheet_id, sheet_name, results)
        format_sheet(sheets_service, spreadsheet_id, sheet_id, row_count)

    sheet_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
    print(f"Xuất thành công! Link: {sheet_url}")
    return sheet_url

if __name__ == "__main__":
    service = gdrive_auth.authenticate_google_drive()
    test_id = input("Nhập URL Folder Drive để test: ")
    if test_id:
        export_to_sheets(service, test_id)
