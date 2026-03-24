import pandas as pd
import time
import os
import math
import random
import json
from concurrent.futures import ThreadPoolExecutor
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

# --- CẤU HÌNH ---
# File chứa link sản phẩm
INPUT_FILE = r"C:\Users\letha\Desktop\TEST\29_01\LAPTOP_LINKS_DISCOUNT_FINAL.csv"

# Thư mục lưu kết quả (Lưu JSONL để an toàn tuyệt đối)
OUTPUT_DIR = r"C:\Users\letha\Desktop\TEST\29_01\FULL_DATA_JSON"
NUM_WORKERS = 8  # Chạy 8 luồng như yêu cầu

if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

# --- 1. KHỞI TẠO DRIVER ---
def init_driver(worker_id):
    options = webdriver.ChromeOptions()
    # Giả lập người dùng thật
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.page_load_strategy = 'eager' 
    prefs = {"profile.managed_default_content_settings.images": 2} # Tắt ảnh
    options.add_experimental_option("prefs", prefs)
    options.add_argument("--log-level=3")
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    # Xếp cửa sổ gọn gàng (Cho 8 worker)
    screen_w = 300; screen_h = 300
    idx = worker_id - 1
    row = idx // 4; col = idx % 4
    driver.set_window_rect(x=col*screen_w, y=row*screen_h, width=screen_w, height=screen_h)
    
    return driver

# --- 2. HÀM CÀO CHI TIẾT (LOGIC MỚI NHẤT) ---
def get_details(driver, base_url):
    url = base_url.rstrip('/')
    target_url = url + '/specs/' if not url.endswith('/specs') else url + '/'

    for attempt in range(3): # Thử tối đa 3 lần
        try:
            driver.get(target_url)
            # Random thời gian nghỉ để tránh bị chặn IP khi chạy 8 luồng
            time.sleep(random.uniform(2.5, 4.5))

            # Xử lý lỗi 524 / Error
            if "524" in driver.title or "Error" in driver.title:
                time.sleep(5); driver.refresh(); time.sleep(3)
                continue

            soup = BeautifulSoup(driver.page_source, 'html.parser')
            data = {}

            # --- A. LẤY SPECS (RAW - GIỮ NGUYÊN RANK) ---
            specs_section = soup.find('div', id='section-specs')
            if specs_section:
                # Dạng Text (CPU, GPU, RAM...)
                rows = specs_section.find_all(class_='lm-catalog-specs-row')
                for row in rows:
                    cols = row.find_all('li')
                    if len(cols) >= 2:
                        k = cols[0].get_text(strip=True).replace(':', '').strip()
                        val_col = cols[1]
                        
                        # Lấy toàn bộ text (bao gồm cả #121 in Top CPUs)
                        v = val_col.get_text(" ", strip=True).replace("See photo", "").strip()
                        if k: data[k] = v

                # Dạng Icon (Webcam, Ports...)
                spec_rows = specs_section.find_all('ul', class_='lm-spec')
                for row in spec_rows:
                    cols = row.find_all('li')
                    if len(cols) >= 2:
                        k = cols[0].get_text(strip=True).replace(':', '').strip()
                        v_elem = cols[1]
                        
                        val = "Unknown"
                        if v_elem.find('i', class_='icon-times'): val = "No"
                        elif v_elem.find('i', class_='icon-check'): val = "Yes"
                        else: 
                            val = v_elem.get_text(" ", strip=True)
                        data[k] = val

            # --- B. LẤY ĐIỂM SỐ (LOGIC FIX LỖI THEO HTML MỚI) ---
            # 1. Total Score (7.5) -> Nằm trong lm-mainGauge -> text-3xl
            try:
                main_gauge = soup.find('div', class_='lm-mainGauge')
                if main_gauge:
                    total_elem = main_gauge.find('text', class_='text-3xl')
                    if total_elem:
                        data['Score_Total'] = total_elem.get_text(strip=True)
            except: pass

            # 2. Sub Scores (9.0, 10.0...) -> Nằm trong lm-gauge -> span text-3xl
            gauges = soup.find_all('div', class_='lm-gauge')
            for gauge in gauges:
                try:
                    score_elem = gauge.find('span', class_='text-3xl') # Điểm số
                    name_elems = gauge.find_all('span', class_='text-xl') # Tên thành phần
                    
                    if score_elem and name_elems:
                        score_val = score_elem.get_text(strip=True)
                        raw_name = name_elems[0].get_text(strip=True) # Lấy tên (Portability...)
                        
                        # Tạo key chuẩn (VD: Score_Portability)
                        key_name = f"Score_{raw_name.replace(' ', '_')}"
                        data[key_name] = score_val
                except: continue

            return data

        except Exception:
            time.sleep(2)
            
    return None

# --- 3. WORKER ---
def worker_task(worker_id, tasks):
    print(f">> [Worker {worker_id}] Bat dau chay {len(tasks)} links...")
    
    # File lưu trữ riêng cho từng worker
    json_file = os.path.join(OUTPUT_DIR, f"data_worker_{worker_id}.jsonl")
    
    # Cơ chế Resume (Chạy tiếp nếu bị ngắt)
    done_urls = set()
    if os.path.exists(json_file):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        obj = json.loads(line)
                        done_urls.add(obj['Url'])
                    except: pass
            
            # Lọc bỏ link đã làm
            tasks = [t for t in tasks if t['Url'] not in done_urls]
            print(f"   [Worker {worker_id}] Phat hien file cu. Da lam: {len(done_urls)}. Con lai: {len(tasks)}")
        except: pass
    
    if not tasks:
        print(f"   [Worker {worker_id}] Da xong het tu truoc!")
        return

    driver = init_driver(worker_id)
    
    # Ghi file (Append mode)
    with open(json_file, 'a', encoding='utf-8') as f:
        for idx, item in enumerate(tasks):
            specs = get_details(driver, item['Url'])
            
            # Gộp dữ liệu gốc + specs mới
            full_data = item.copy()
            if specs:
                full_data.update(specs)
            
            # Lưu ngay lập tức
            f.write(json.dumps(full_data, ensure_ascii=False) + "\n")
            f.flush()
            
            if idx % 50 == 0:
                print(f"   [Worker {worker_id}] >> Tien do: {idx}/{len(tasks)}")
    
    driver.quit()
    print(f">> [Worker {worker_id}] HOAN TAT!")

# --- 4. MAIN ---
if __name__ == "__main__":
    print(f"=== FULL SCRAPE: 8 WORKERS - RAW JSON - FIXED SCORES ===")
    
    if not os.path.exists(INPUT_FILE):
        print("Loi: Khong tim thay file Input."); exit()
        
    df = pd.read_csv(INPUT_FILE)
    all_tasks = df.to_dict('records')
    print(f"Tong so link: {len(all_tasks)}")

    # Chia việc cho 8 worker
    chunk_size = math.ceil(len(all_tasks) / NUM_WORKERS)
    chunks = [all_tasks[i:i + chunk_size] for i in range(0, len(all_tasks), chunk_size)]
    
    with ThreadPoolExecutor(max_workers=NUM_WORKERS) as executor:
        futures = [executor.submit(worker_task, i+1, chunk) for i, chunk in enumerate(chunks)]
        for future in futures:
            future.result()

    print("\n" + "="*50)
    print("DA CAO XONG TOAN BO DU LIEU!")
    print("Hay chay file 'JSON_TO_PERFECT_CSV.py' de gop ket qua.")
    print("="*50)