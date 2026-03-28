import os
import glob
import threading
from google.oauth2 import service_account
from googleapiclient.discovery import build
from rich.console import Console

console = Console()

SA_DIR = "accounts"
SA_SCOPES = ['https://www.googleapis.com/auth/drive']

class SAManager:
    def __init__(self):
        self.sa_files = []
        self.current_idx = 0
        self.lock = threading.Lock()
        self.init_dir()
        
    def init_dir(self):
        if not os.path.exists(SA_DIR):
            os.makedirs(SA_DIR)

    def refresh_sa_list(self):
        self.init_dir()
        self.sa_files = glob.glob(os.path.join(SA_DIR, "*.json"))
            
    def get_sa_count(self):
        self.refresh_sa_list()
        return len(self.sa_files)
        
    def get_next_service(self):
        self.refresh_sa_list()
        
        with self.lock:
            if not self.sa_files:
                return None
            sa_file = self.sa_files[self.current_idx]
            self.current_idx = (self.current_idx + 1) % len(self.sa_files)
            
        try:
            # Build the service object dynamically for thread-safety and dynamic loading
            creds = service_account.Credentials.from_service_account_file(sa_file, scopes=SA_SCOPES)
            return build('drive', 'v3', credentials=creds)
        except Exception as e:
            console.print(f"[red]Lỗi khi load SA config {sa_file}: {e}[/red]")
            return None

sa_manager = SAManager()
