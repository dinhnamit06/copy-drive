import os
import io
import time
import requests
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from rich.progress import Progress, TextColumn, BarColumn, TimeRemainingColumn, TransferSpeedColumn, DownloadColumn
from rich.console import Console

console = Console()

class FastChunkDownloader:
    def __init__(self, url, dest_path, num_threads=8):
        self.url = url
        self.dest_path = dest_path
        self.num_threads = num_threads
        self.file_size = 0
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

    def get_file_info(self):
        try:
            # Send HEAD request to get file size and check if Accept-Ranges is supported
            response = requests.head(self.url, headers=self.headers, allow_redirects=True)
            if response.status_code == 200:
                self.file_size = int(response.headers.get('content-length', 0))
                # Fallback to GET if HEAD does not specify length (some servers don't)
                if self.file_size == 0:
                    response_get = requests.get(self.url, headers=self.headers, stream=True)
                    self.file_size = int(response_get.headers.get('content-length', 0))
                    response_get.close()
                    
                accept_ranges = response.headers.get('accept-ranges') == 'bytes'
                return True, accept_ranges
            return False, False
        except Exception as e:
            console.print(f"[red]Lỗi khi lấy thông tin file ({self.url}): {e}[/red]")
            return False, False

    def download_chunk(self, start, end, progress, task_id):
        headers = self.headers.copy()
        headers['Range'] = f'bytes={start}-{end}'
        
        try:
            response = requests.get(self.url, headers=headers, stream=True, timeout=30)
            response.raise_for_status()

            # Viết vào đúng offset của file (Mở ở chế độ read-write binary)
            with open(self.dest_path, "rb+") as f:
                f.seek(start)
                for chunk in response.iter_content(chunk_size=1024 * 1024):  # 1MB chunks
                    if chunk:
                        f.write(chunk)
                        progress.update(task_id, advance=len(chunk))
        except Exception as e:
            console.print(f"\n[red]Lỗi tải chunk [{start}-{end}]: {e}[/red]")
            # Trong phiên bản thực tế nên thêm logic retry chunk ở đây

    def download(self):
        console.print(f"[cyan]Đang chuẩn bị tải file từ: {self.url} ...[/cyan]")
        success, accept_ranges = self.get_file_info()

        if not success or self.file_size == 0:
            console.print("[red]Không lấy được kích thước file. Chuyển sang tải đơn luồng...[/red]")
            self.download_single_thread()
            return

        console.print(f"[green]Kích thước tệp: {self.file_size / (1024*1024):.2f} MB[/green]")

        if not accept_ranges:
            console.print("[yellow]Server không hỗ trợ chia nhỏ lệnh tải (Range). Bắt buộc tải đơn luồng.[/yellow]")
            self.download_single_thread()
            return

        # Pre-allocate buffer file
        with open(self.dest_path, "wb") as f:
            f.truncate(self.file_size)

        chunk_size = self.file_size // self.num_threads
        chunks = []
        
        for i in range(self.num_threads):
            start = i * chunk_size
            # Chunk cuối cùng sẽ nhận hết số byte còn dư
            end = start + chunk_size - 1 if i < self.num_threads - 1 else self.file_size - 1
            chunks.append((start, end))

        with Progress(
            TextColumn("[bold blue]{task.description}"),
            BarColumn(bar_width=40),
            "[progress.percentage]{task.percentage:>3.1f}%",
            "•",
            DownloadColumn(),
            "•",
            TransferSpeedColumn(),
            "•",
            TimeRemainingColumn(),
            console=console
        ) as progress:
            task_id = progress.add_task("Tải xuống", total=self.file_size)

            with ThreadPoolExecutor(max_workers=self.num_threads) as executor:
                futures = []
                for start, end in chunks:
                    futures.append(executor.submit(self.download_chunk, start, end, progress, task_id))
                
                # Chờ các chunk hoàn thành
                for future in as_completed(futures):
                    future.result()

        console.print(f"[bold green]✓ Đã tải xong: {self.dest_path}[/bold green]")

    def download_single_thread(self):
        with requests.get(self.url, stream=True, headers=self.headers) as r:
            r.raise_for_status()
            with open(self.dest_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
        console.print(f"[bold green]✓ Đã tải xong: {self.dest_path}[/bold green]")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aria2-like Multi-threaded Downloader cho Direct Link/Fshare/Mega")
    parser.add_argument("url", help="Direct URL để tải xuống")
    parser.add_argument("-o", "--output", default="downloaded_file", help="Tên file lưu lại")
    parser.add_argument("-t", "--threads", type=int, default=16, help="Số luồng (mặc định 16)")
    
    args = parser.parse_args()
    
    try:
        downloader = FastChunkDownloader(args.url, args.output, num_threads=args.threads)
        downloader.download()
    except KeyboardInterrupt:
        console.print("\n[yellow]Hủy thao tác![/yellow]")
