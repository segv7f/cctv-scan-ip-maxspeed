#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import requests
import re
import colorama
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import queue
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Colors
red    = "\033[0;31m"
green  = "\033[0;32m"
yellow = "\033[0;33m"
blue   = "\033[0;34m"
purple = "\033[0;35m"
cyan   = "\033[0;36m"
white  = "\033[0;37m"
reset  = "\033[0m"

# Banner
print(green + '''
  _______
 |__/-\[]|
 |  (_)  |
 |_______|
    /|\
''' + reset)

# Countries list
countries = ["US", "JP", "IT", "KR", "FR", "DE", "TW", "RU", "GB", "NL",
             "CZ", "TR", "AT", "CH", "ES", "CA", "SE", "IL", "PL", "IR",
             "NO", "RO", "VN", "IN", "BE", "BR", "BG", "ID", "DK", "AR",
             "MX", "FI", "CN", "CL", "ZA", "SK", "HU", "IE", "EG", "TH",
             "UA", "RS", "HK", "GR", "PT", "LV", "SG", "IS", "MY", "CO",
             "TN", "EE", "DO", "SI", "EC", "LT", "PS", "NZ", "BD", "PA",
             "MD", "NI", "MT", "TT", "SA", "HR", "CY", "PK", "AE", "KZ",
             "KW", "VE", "GE", "ME", "SV", "LU", "CW", "PR", "CR", "BY",
             "AL", "LI", "BA", "PY", "PH", "FO", "GT", "NP", "PE", "UY",
             "-", "AD", "AG", "AM", "AO", "AU", "AW", "AZ", "BB", 
             "BQ", "BS", "BW", "CG", "CI", "DZ", "FJ", "GA", "GG", "GL",
             "GP", "GU", "GY", "HN", "JE", "JM", "JO", "KE", "KH", "KN",
             "KY", "LA", "LB", "LK", "MA", "MG", "MK", "MN", "MO", "MQ",
             "MU", "NA", "NC", "NG", "QA", "RE", "SD", "SN", "SR", "ST",
             "SY", "TZ", "UG", "UZ", "VC", "BJ", "MM", "BN", "TL"]

country_names = [
    "United States", "Japan", "Italy", "Korea", "France", "Germany", "Taiwan", 
    "Russian Federation", "United Kingdom", "Netherlands", "Czech Republic", 
    "Turkey", "Austria", "Switzerland", "Spain", "Canada", "Sweden", "Israel", 
    "Iran", "Poland", "Norway", "Romania", "Vietnam", "India", "Belgium", 
    "Brazil", "Bulgaria", "Indonesia", "Denmark", "Argentina", "Mexico", 
    "Finland", "China", "Chile", "South Africa", "Slovakia", "Hungary", 
    "Ireland", "Egypt", "Thailand", "Ukraine", "Serbia", "Hong Kong", "Greece", 
    "Portugal", "Latvia", "Singapore", "Iceland", "Malaysia", "Colombia", 
    "Tunisia", "Estonia", "Dominican Republic", "Slovenia", "Ecuador", 
    "Lithuania", "Palestinian", "New Zealand", "Bangladesh", "Panama", "Moldova", 
    "Nicaragua", "Malta", "Trinidad And Tobago", "Saudi Arabia", "Croatia", 
    "Cyprus", "Pakistan", "United Arab Emirates", "Kazakhstan", "Kuwait", 
    "Venezuela", "Georgia", "Montenegro", "El Salvador", "Luxembourg", "Curacao", 
    "Puerto Rico", "Costa Rica", "Belarus", "Albania", "Liechtenstein", 
    "Bosnia And Herzegovia", "Paraguay", "Philippines", "Faroe Islands", 
    "Guatemala", "Nepal", "Peru", "Uruguay", "Extra", "Andorra", "Antigua And Barbuda", 
    "Armenia", "Angola", "Australia", "Aruba", "Azerbaijan", "Barbados", "Bonaire", 
    "Bahamas", "Botswana", "Congo", "Ivory Coast", "Algeria", "Fiji", "Gabon", 
    "Guernsey", "Greenland", "Guadeloupe", "Guam", "Guyana", "Honduras", "Jersey", 
    "Jamaica", "Jordan", "Kenya", "Cambodia", "Saint Kitts", "Cayman Islands", 
    "Laos", "Lebanon", "Sri Lanka", "Morocco", "Madagascar", "Macedonia", "Mongolia", 
    "Macao", "Martinique", "Mauritius", "Namibia", "New Caledonia", "Nigeria", 
    "Qatar", "Reunion", "Sudan", "Senegal", "Suriname", "Sao Tome And Principe", 
    "Syria", "Tanzania", "Uganda", "Uzbekistan", "Saint Vincent", "Benin", 
    "Myanmar", "Brunei", "East Timor"
]

# Global variables
total_cameras_found = 0
found_ips = set()
lock = threading.Lock()
stop_scanning = False
request_count = 0
total_requests = 0

RESULTS_DIR = "cctv_results"
os.makedirs(RESULTS_DIR, exist_ok=True)

# Session management
def create_session():
    session = requests.Session()
    retry = Retry(total=2, backoff_factor=0.1, status_forcelist=[500,502,503,504])
    adapter = HTTPAdapter(pool_connections=200, pool_maxsize=200, max_retries=retry)
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    return session

# File handling
def save_ip(ip):
    with open(os.path.join(RESULTS_DIR, "all_cameras.txt"), "a", encoding='utf-8') as f:
        f.write(ip + "\n")

def save_ip_country(ip, country_code):
    with open(os.path.join(RESULTS_DIR, f"{country_code}_CAMERA-CCTV.txt"), "a", encoding='utf-8') as f:
        f.write(ip + "\n")

def extract_ip_from_view(view_id, country_name, country_code):
    global total_cameras_found, request_count
    
    session = create_session()
    try:
        url = f"http://www.insecam.org/en/view/{view_id}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Connection": "keep-alive",
        }
        
        res = session.get(url, headers=headers, timeout=5)
        
        with lock:
            request_count += 1
            if request_count % 50 == 0:
                print(cyan + f"[Requests] {request_count}/{total_requests} completed", end='\r')
        
        if res.status_code == 200:
            # Tìm IP trong trang
            ip_pattern = r'(?:http://)?(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?::\d{2,5})?)'
            matches = re.findall(ip_pattern, res.text)
            
            for ip in matches:
                if re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?::\d{2,5})?$', ip):
                    ip_full = f"http://{ip}" if ':' in ip else f"http://{ip}:80"
                    
                    with lock:
                        if ip_full not in found_ips:
                            found_ips.add(ip_full)
                            total_cameras_found += 1
                            print(f"\n{red}[FOUND] {ip_full}{reset}")
                            save_ip(ip_full)
                            save_ip_country(ip_full, country_code)
                    return ip_full
    except:
        pass
    finally:
        session.close()
    
    return None

def scan_country(country_code, country_name):
    global total_requests, request_count
    
    print(f"\n{yellow}[+] Scanning {country_name} ({country_code})...{reset}")
    
    session = create_session()
    try:
        url = f"http://www.insecam.org/en/bycountry/{country_code}"
        res = session.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        
        if res.status_code != 200:
            print(red + f"[-] Error: {res.status_code}" + reset)
            return
        
        # Tìm tất cả view IDs
        view_ids = list(set(re.findall(r'/en/view/(\d+)', res.text)))
        total_views = len(view_ids)
        
        if total_views == 0:
            print(yellow + "[!] No cameras found" + reset)
            return
        
        print(green + f"[+] Found {total_views} cameras. Scanning ALL..." + reset)
        
        # Reset counters
        total_requests = total_views
        request_count = 0
        
        # Scan với nhiều threads
        with ThreadPoolExecutor(max_workers=200) as executor:
            futures = []
            for vid in view_ids:
                if stop_scanning:
                    break
                future = executor.submit(extract_ip_from_view, vid, country_name, country_code)
                futures.append(future)
            
            # Chờ hoàn thành
            for future in as_completed(futures):
                if stop_scanning:
                    break
        
        print(f"\n{green}[+] Completed {country_name}: Found {total_cameras_found} total{reset}")
        
    except Exception as e:
        print(red + f"[-] Error: {str(e)[:50]}" + reset)
    finally:
        session.close()

def print_menu():
    os.system('clear' if os.name == 'posix' else 'cls')
    print(green + '''
╔══════════════════════════════════════════════════════════╗
╠══════════════════════════════════════════════════════════╣
║  [1-147] Quét từng quốc gia                              ║
║  [148]   Quét TẤT CẢ 147 quốc gia (FULL AUTO)           ║
║  [149]   Quét ĐÔNG NAM Á (11 nước)                       ║
║  [150]   Quét CUSTOM (nhập số, cách nhau bằng dấu phẩy)  ║
║  [0]     Thoát                                           ║
╚══════════════════════════════════════════════════════════╝
''' + reset)
    
    # Hiển thị danh sách quốc gia dạng cột
    print(cyan + "\nDANH SÁCH QUỐC GIA:" + reset)
    for i in range(0, len(countries), 4):
        line = ""
        for j in range(4):
            if i + j < len(countries):
                idx = i + j
                line += f"{idx+1:3d}. {country_names[idx][:20]:20s}"
        print(line)

def scan_all_countries():
    print(f"\n{yellow}[+] BẮT ĐẦU QUÉT TẤT CẢ {len(countries)} QUỐC GIA{reset}")
    print(cyan + "[!] Quá trình này có thể mất vài phút. Nhấn Ctrl+C để dừng.\n" + reset)
    
    start_time = time.time()
    for i, (code, name) in enumerate(zip(countries, country_names), 1):
        if stop_scanning:
            break
        print(f"\n{white}[{i}/{len(countries)}] {reset}", end="")
        scan_country(code, name)
    
    elapsed = time.time() - start_time
    print(f"\n{green}[+] HOÀN THÀNH! Tổng thời gian: {elapsed:.1f} giây{reset}")
    print(f"[+] Tổng số camera tìm được: {total_cameras_found}")

def scan_southeast_asia():
    sea_codes = ["VN", "ID", "TH", "SG", "MY", "PH", "KH", "LA", "MM", "BN", "TL"]
    sea_names = []
    for code in sea_codes:
        if code in countries:
            idx = countries.index(code)
            sea_names.append(country_names[idx])
    
    print(f"\n{yellow}[+] Quét ĐÔNG NAM Á ({len(sea_codes)} nước){reset}")
    for code, name in zip(sea_codes, sea_names):
        if stop_scanning:
            break
        scan_country(code, name)

def scan_custom_list():
    try:
        nums = input(cyan + "Nhập số thứ tự các nước (cách nhau bằng dấu phẩy, VD: 1,5,10,23): " + reset)
        indices = [int(x.strip()) - 1 for x in nums.split(',') if x.strip()]
        
        valid_indices = [i for i in indices if 0 <= i < len(countries)]
        
        if not valid_indices:
            print(red + "Không có số hợp lệ!" + reset)
            return
        
        print(f"\n{yellow}[+] Quét {len(valid_indices)} nước tùy chọn{reset}")
        for idx in valid_indices:
            if stop_scanning:
                break
            scan_country(countries[idx], country_names[idx])
            
    except ValueError:
        print(red + "Nhập không hợp lệ! Vui lòng nhập số." + reset)

def main():
    colorama.init()
    global total_cameras_found, stop_scanning
    
    while True:
        try:
            print_menu()
            choice = input("\n" + cyan + "LỰA CHỌN CỦA BẠN (0-150): " + reset).strip()
            
            if choice == '0':
                print(yellow + "\n[!] Tạm biệt!" + reset)
                break
            
            # Reset variables
            total_cameras_found = 0
            found_ips.clear()
            stop_scanning = False
            
            # Clear old files
            for f in os.listdir(RESULTS_DIR):
                try:
                    os.remove(os.path.join(RESULTS_DIR, f))
                except:
                    pass
            
            # Process choice
            if choice == '148':  # All countries
                scan_all_countries()
            elif choice == '149':  # Southeast Asia
                scan_southeast_asia()
            elif choice == '150':  # Custom list
                scan_custom_list()
            else:  # Single country
                try:
                    num = int(choice)
                    if 1 <= num <= len(countries):
                        idx = num - 1
                        scan_country(countries[idx], country_names[idx])
                    else:
                        print(red + f"Vui lòng chọn từ 1 đến {len(countries)}" + reset)
                except ValueError:
                    print(red + "Vui lòng nhập số!" + reset)
            
            # Show results
            if total_cameras_found > 0:
                print(f"\n{green}════════════════════════════════════════════")
                print(f"✅ TỔNG KẾT: {total_cameras_found} CAMERA")
                print(f"📁 Lưu trong thư mục: {RESULTS_DIR}/")
                print(f"📄 File: all_cameras.txt và các file theo quốc gia")
                print(f"📌 Format: http://IP:PORT")
                print(f"════════════════════════════════════════════{reset}")
            else:
                print(f"\n{yellow}[!] Không tìm thấy camera nào!{reset}")
            
            input("\n" + cyan + "Nhấn Enter để tiếp tục..." + reset)
            
        except KeyboardInterrupt:
            stop_scanning = True
            print(yellow + "\n\n[!] Đã dừng bởi người dùng" + reset)
            input("Nhấn Enter để tiếp tục...")
        except Exception as e:
            print(red + f"\n[-] Lỗi: {e}" + reset)
            input("Nhấn Enter để tiếp tục...")

if __name__ == "__main__":
    main()