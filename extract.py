#!/usr/bin/env python3
"""
Goodreads Dataset Downloader

Downloads the specified Goodreads dataset files:
1. goodreads_books.json.gz (~2GB) - Detailed book graph
2. book_id_map.csv - Book ID mapping file
3. user_id_map.csv - User ID mapping file (bonus for completeness)

Usage: python goodreads_downloader.py [output_directory]
"""

import os
import sys
import requests
from pathlib import Path
import time
from urllib.parse import urlparse
from utility import setup_logging, format_time  # Fixed typo: utlity -> utility
import re

# Setup logger at module level
logger = setup_logging("extract.log")

class GoodreadsDownloader:
    def __init__(self, output_dir="goodreads_data"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # File URLs and information (Updated with correct URLs from mcauleylab.ucsd.edu)
        self.files_to_download = {
            'goodreads_books.json.gz': {
                'url': 'https://mcauleylab.ucsd.edu/public_datasets/gdrive/goodreads/goodreads_books.json.gz',
                'size': '~2GB',
                'description': 'Detailed book graph with about 2.3M books'
            },
            'book_id_map.csv': {
                'url': 'https://mcauleylab.ucsd.edu/public_datasets/gdrive/goodreads/book_id_map.csv',
                'size': 'Small',
                'description': 'Book ID mapping file'
            },
            'user_id_map.csv': {
                'url': 'https://mcauleylab.ucsd.edu/public_datasets/gdrive/goodreads/user_id_map.csv',
                'size': 'Small',
                'description': 'User ID mapping file'
            },
            'goodreads_book_authors.json.gz': {
                'url': 'https://mcauleylab.ucsd.edu/public_datasets/gdrive/goodreads/goodreads_book_authors.json.gz',
                'size': 'Small',
                'description': 'Authors file'
            },
            'goodreads_interactions.csv': {
                'url': 'https://mcauleylab.ucsd.edu/public_datasets/gdrive/goodreads/goodreads_interactions.csv',
                'size': 'Large',
                'description': 'User interactions file'
            },
            'liked_books.csv': {
                'url': 'https://drive.usercontent.google.com/u/0/uc?id=1dhPhfD5hAOJjrdf8JhvbOPxDpF4qWYnb&export=download',
                'size': 'Small',
                'description': 'Liked Books file'
            }
        }
    
    def format_bytes(self, bytes_count):
        """Convert bytes to human readable format"""
        if bytes_count == 0:
            return "0B"
        
        sizes = ['B', 'KB', 'MB', 'GB', 'TB']
        i = 0
        while bytes_count >= 1024 and i < len(sizes) - 1:
            bytes_count /= 1024.0
            i += 1
        
        return f"{bytes_count:.2f}{sizes[i]}"
    
    def download_from_google_drive(self, url, filepath, chunk_size=1024*1024):
        """Special handler for Google Drive downloads"""
        session = requests.Session()
        
        try:
            # First request to get the file
            response = session.get(url, stream=True, timeout=30)
            
            # Check if Google Drive shows virus scan warning
            if "virus scan warning" in response.text.lower() or "too large" in response.text.lower():
                # Look for the confirm link in the response
                confirm_pattern = r'href="(/uc\?export=download[^"]*)"'
                match = re.search(confirm_pattern, response.text)
                
                if match:
                    confirm_url = "https://drive.google.com" + match.group(1).replace('&amp;', '&')
                    logger.info("Large file detected, bypassing virus scan warning...")
                    response = session.get(confirm_url, stream=True, timeout=30)
                else:
                    # Alternative approach - try to extract download URL from form
                    token_pattern = r'name="confirm" value="([^"]*)"'
                    token_match = re.search(token_pattern, response.text)
                    if token_match:
                        token = token_match.group(1)
                        confirm_url = f"{url}&confirm={token}"
                        logger.info("Using confirmation token...")
                        response = session.get(confirm_url, stream=True, timeout=30)
            
            response.raise_for_status()
            return response
            
        except Exception as e:
            logger.error(f"Google Drive download error: {e}")
            return None
    
    def download_file(self, filename, url, chunk_size=1024*1024):
        """Download a single file with progress tracking"""
        filepath = self.output_dir / filename
        
        # Check if it's a Google Drive URL
        is_gdrive = 'drive.google.com' in url or 'drive.usercontent.google.com' in url
        
        try:
            if not is_gdrive:
                # First request HEAD to get file size for non-Google Drive URLs
                head = requests.head(url, allow_redirects=True, timeout=30)
                total_size = int(head.headers.get('content-length', 0))
            else:
                total_size = 0  # Google Drive doesn't always provide content-length in HEAD

            # Check if file already exists AND size matches
            if filepath.exists() and not is_gdrive:
                local_size = filepath.stat().st_size
                if total_size > 0 and local_size == total_size:
                    logger.info(f"File {filename} already exists and is complete ({self.format_bytes(local_size)}). Skipping download.")
                    return True
                else:
                    logger.warning(f"File {filename} exists but may be incomplete (local: {self.format_bytes(local_size)}, expected: {self.format_bytes(total_size)}). Re-downloading...")
                    filepath.unlink()  # delete incomplete file
        except Exception as e:
            logger.warning(f"Could not fetch file size for {filename}: {e}")
            total_size = 0

        try:
            # Start the download
            if is_gdrive:
                response = self.download_from_google_drive(url, filepath, chunk_size)
                if not response:
                    return False
            else:
                response = requests.get(url, stream=True, timeout=30)
                response.raise_for_status()
            
            # Get total file size if available
            if total_size == 0:
                total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(filepath, 'wb') as file:
                start_time = time.time()
                last_progress_time = start_time
                
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:
                        file.write(chunk)
                        downloaded += len(chunk)
                        
                        # Show progress every 5 seconds
                        current_time = time.time()
                        if current_time - last_progress_time >= 5:
                            if total_size > 0:
                                percent = (downloaded / total_size) * 100
                                elapsed_time = current_time - start_time
                                speed = downloaded / elapsed_time if elapsed_time > 0 else 0
                                
                                logger.info(f"Progress: {percent:.1f}% "
                                           f"({self.format_bytes(downloaded)}/{self.format_bytes(total_size)}) "
                                           f"Speed: {self.format_bytes(speed)}/s")
                            else:
                                elapsed_time = current_time - start_time
                                speed = downloaded / elapsed_time if elapsed_time > 0 else 0
                                logger.info(f"Downloaded: {self.format_bytes(downloaded)} "
                                           f"Speed: {self.format_bytes(speed)}/s")
                            
                            last_progress_time = current_time
            
            # Final statistics
            total_time = time.time() - start_time
            avg_speed = downloaded / total_time if total_time > 0 else 0
            
            logger.info(f"[OK] Successfully downloaded {filename}")
            logger.info(f"  Size: {self.format_bytes(downloaded)}")
            logger.info(f"  Time: {format_time(total_time)}")
            logger.info(f"  Average speed: {self.format_bytes(avg_speed)}/s")
            
            return True
            
        except requests.exceptions.RequestException as e:
            logger.error(f"[X] Failed to download {filename}: {e}")
            # Clean up partial file
            if filepath.exists():
                filepath.unlink()
            return False
        except Exception as e:
            logger.error(f"[X] Unexpected error downloading {filename}: {e}")
            # Clean up partial file
            if filepath.exists():
                filepath.unlink()
            return False
    
    def download_all(self):
        """Download all specified files"""
        logger.info("=" * 60)
        logger.info("Goodreads Dataset Downloader")
        logger.info("=" * 60)
        logger.info(f"Output directory: {self.output_dir.absolute()}")
        logger.info("")
        
        # Display what will be downloaded
        logger.info("Files to download:")
        for filename, info in self.files_to_download.items():
            logger.info(f"  • {filename} ({info['size']}) - {info['description']}")
        logger.info("")
        
        successful_downloads = []
        failed_downloads = []
        
        for filename, info in self.files_to_download.items():
            logger.info("-" * 60)
            success = self.download_file(filename, info['url'])
            
            if success:
                successful_downloads.append(filename)
            else:
                failed_downloads.append(filename)
            
            # Small delay between downloads
            time.sleep(1)
        
        # Final summary
        logger.info("=" * 60)
        logger.info("Download Summary")
        logger.info("=" * 60)
        
        if successful_downloads:
            logger.info(f"[OK] Successfully downloaded {len(successful_downloads)} files:")
            for filename in successful_downloads:
                filepath = self.output_dir / filename
                if filepath.exists():
                    size = self.format_bytes(filepath.stat().st_size)
                    logger.info(f"  • {filename} ({size})")
        
        if failed_downloads:
            logger.error(f"[X] Failed to download {len(failed_downloads)} files:")
            for filename in failed_downloads:
                logger.error(f"  • {filename}")
                # Delete the incomplete/failed file
                local_path = self.output_dir / filename
                if local_path.exists():
                    try:
                        local_path.unlink()
                        logger.warning(f"Deleted incomplete file: {local_path}")
                    except Exception as e:
                        logger.error(f"Could not delete {local_path}: {e}")
        
        logger.info(f"\nAll files saved to: {self.output_dir.absolute()}")
        
        return len(failed_downloads) == 0

def main():
    # Print usage information
    if len(sys.argv) > 2:
        print("Usage: python goodreads_downloader.py [output_directory]")
        print("\nExamples:")
        print("  python goodreads_downloader.py                # Download to ./goodreads_data/")
        print("  python goodreads_downloader.py data/extract   # Download to ./data/extract/")
        print("\nFiles that will be downloaded:")
        print("  • goodreads_books.json.gz (~2GB) - Detailed book metadata")
        print("  • book_id_map.csv - Book ID mapping")
        print("  • user_id_map.csv - User ID mapping")
        print("  • goodreads_book_authors.json.gz - Authors data")
        print("  • goodreads_interactions.csv - User interactions")
        print("  • liked_books.csv - Liked books from Google Drive")
        sys.exit(1)
    
    # Determine output directory
    if len(sys.argv) == 2:
        output_dir = sys.argv[1]
    else:
        output_dir = "goodreads_data"
    
    # Create downloader and start downloads
    downloader = GoodreadsDownloader(output_dir)
    
    try:
        success = downloader.download_all()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        logger.info("\nDownload interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()