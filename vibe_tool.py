import os
import sys
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.text import Text

import gdrive_fast_copy
import universal_downloader

console = Console()

def print_header():
    os.system('cls' if os.name == 'nt' else 'clear')
    title = Text("🚀 VIBE CODING - SUPER FAST CLOUD TOOL 🚀", justify="center", style="bold cyan")
    console.print(Panel(title, border_style="green"))
    console.print("[yellow]Bản quyền của chuyên gia AI Vibe Coding[/yellow]\n", justify="center")

def main():
    while True:
        print_header()
        console.print("[bold]Chọn chức năng bạn muốn sử dụng:[/bold]")
        console.print("  [1] ⚡ Google Drive: Copy Siêu Tốc (Server-to-Server, max 2GB/s)")
        console.print("  [2] 📥 Universal Downloader: Tải File đa luồng (Direct Link, Fshare, Mega, Drive)")
        console.print("  [3] 🔑 Cấp quyền / Xác thực lại Google Drive")
        console.print("  [0] ❌ Thoát")
        
        choice = Prompt.ask("\nNhập lựa chọn của bạn", choices=["0", "1", "2", "3"])
        
        if choice == "0":
            console.print("[cyan]Cảm ơn bạn đã sử dụng tool. Chào tạm biệt![/cyan]")
            sys.exit(0)
            
        elif choice == "1":
            console.print("\n[bold cyan]--- GOOGLE DRIVE SERVER COPY ---[/bold cyan]")
            console.print("[dim]Tính năng này sẽ copy trực tiếp file/folder từ 1 link share sang Drive cá nhân của bạn, không tốn băng thông máy.[/dim]")
            url = Prompt.ask("Nhập Link hoặc ID File/Folder được chia sẻ")
            threads = Prompt.ask("Số luồng copy đồng thời (mặc định 15)", default="15")
            try:
                gdrive_fast_copy.start_copy(url, max_threads=int(threads))
            except Exception as e:
                console.print(f"[red]Lỗi: {e}[/red]")
            Prompt.ask("\nNhấn Enter để quay lại")
            
        elif choice == "2":
            console.print("\n[bold cyan]--- UNIVERSAL MULTI-THREAD DOWNLOADER ---[/bold cyan]")
            console.print("[dim]Nhập Direct Link của file cần tải. Tool sẽ tự chia nhỏ và mở max luồng kết nối.[/dim]")
            url = Prompt.ask("Nhập URL (Direct link)")
            out = Prompt.ask("Nhập tên file lưu lại (VD: file.zip) hoặc để trống tải tự động", default="downloaded_file")
            threads = Prompt.ask("Số luồng kết nối (mặc định 16)", default="16")
            try:
                downloader = universal_downloader.FastChunkDownloader(url, out, num_threads=int(threads))
                downloader.download()
            except Exception as e:
                console.print(f"[red]Lỗi: {e}[/red]")
            Prompt.ask("\nNhấn Enter để quay lại")
            
        elif choice == "3":
            console.print("\n[bold cyan]--- XÁC THỰC GOOGLE DRIVE ---[/bold cyan]")
            import gdrive_auth
            if os.path.exists('token.json'):
                confirm = Prompt.ask("Token đã tồn tại. Bạn có muốn xóa để xác thực lại từ đầu không? (y/n)", choices=["y", "n"])
                if confirm == "y":
                    os.remove('token.json')
                    console.print("[green]Đã xóa token.json.[/green]")
            service = gdrive_auth.authenticate_google_drive()
            if service:
                console.print("\n[bold green]Xác thực hoàn tất. Bạn đã có thể dùng tính năng Copy Siêu Tốc![/bold green]")
            Prompt.ask("\nNhấn Enter để quay lại")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
