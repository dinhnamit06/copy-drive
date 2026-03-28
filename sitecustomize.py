"""
sitecustomize.py - Tự động load trước mọi module Python.
Force UTF-8 encoding cho toàn bộ quá trình, fix lỗi charmap trên Windows.
"""
import sys
import io

# Force UTF-8 cho stdout và stderr
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
