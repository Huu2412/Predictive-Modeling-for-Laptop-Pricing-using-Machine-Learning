import pandas as pd
import glob
import os
import json


# Thư mục chứa các file .jsonl mà 8 worker đã tạo ra
JSON_DIR = r"C:\Users\admin\TEST CODE\ADY\Test_31_01\FULL_DATA_JSON"

# File CSV kết quả cuối cùng
FINAL_CSV = r"C:\Users\admin\TEST CODE\ADY\Test_31_01\FINAL_RESULT.csv"

def convert_json_to_csv():
    print(f">> Dang quet file trong thu muc: {JSON_DIR} ...")
    
    # Tìm tất cả các file có đuôi .jsonl
    all_files = glob.glob(os.path.join(JSON_DIR, "*.jsonl"))
    
    if not all_files:
        print("LOI: Khong tim thay file .jsonl nao! Ban da chay tool cao du lieu chua?")
        return

    print(f">> Tim thay {len(all_files)} file du lieu. Dang doc noi dung...")

    data_list = []
    total_lines = 0
    
    # Đọc từng file một
    for f in all_files:
        print(f"   - Dang doc: {os.path.basename(f)}")
        with open(f, 'r', encoding='utf-8') as file:
            for line in file:
                line = line.strip()
                if line:
                    try:
                        # Chuyển chuỗi JSON thành Dictionary
                        data_object = json.loads(line)
                        data_list.append(data_object)
                        total_lines += 1
                    except json.JSONDecodeError:
                        pass # Bỏ qua dòng lỗi (nếu có)
    
    if not data_list:
        print("LOI: File co ton tai nhung khong co du lieu ben trong!")
        return

    print(f">> Tong cong doc duoc: {total_lines} dong du lieu.")
    print(">> Dang chuyen doi sang bang (DataFrame) va sap xep cot...")

    # --- PANDAS MAGIC: TỰ ĐỘNG CĂN CHỈNH CỘT ---
    df = pd.DataFrame(data_list)
    
    # DANH SÁCH CỘT ƯU TIÊN (Xếp những cái này lên đầu cho đẹp)
    priority_cols = [
        # 1. Thông tin cơ bản
        'Url', 'Brand', 'Name', 'Price', 'Price_Range', 'Discount', 
        
        # 2. Điểm số (SCORES) - Quan trọng nhất
        'Score_Total', 
        'Score_Portability', 
        'Score_Display', 
        'Score_For_Work', 
        'Score_For_Gaming',
        
        # 3. Cấu hình cốt lõi (Specs)
        'CPU', 'GPU', 
        'RAM', 'HDD/SSD', 
        'Display', 
        'OS', 
        'Dimensions', 'Weight', 'Body Material',
        
        # 4. Tính năng & Cổng kết nối
        'Battery', 'Web camera', 'Fingerprint reader', 'Backlit keyboard',
        'HDMI', 'Card Reader', 'Wi-Fi', 'Bluetooth'
    ]
    
    # Logic sắp xếp: Cột ưu tiên đứng trước + Các cột còn lại (cổng USB lạ, v.v.) đứng sau
    existing_cols = list(df.columns)
    
    # Lọc những cột ưu tiên thực sự có trong dữ liệu
    sorted_cols = [c for c in priority_cols if c in existing_cols]
    
    # Lấy nốt các cột còn lại (chưa được nhắc tên trong priority)
    remaining_cols = [c for c in existing_cols if c not in sorted_cols]
    
    # Gộp lại
    final_cols = sorted_cols + remaining_cols
    df = df[final_cols]
    
    # --- LƯU FILE ---
    print(f">> Dang luu file CSV xuong dia cung...")
    # encoding='utf-8-sig' giúp mở bằng Excel không bị lỗi phông chữ
    df.to_csv(FINAL_CSV, index=False, encoding='utf-8-sig')
    
    print("="*50)
    print("XONG! DA TAO FILE CSV HOAN CHINH.")
    print(f"File ket qua: {FINAL_CSV}")
    print("="*50)

if __name__ == "__main__":
    convert_json_to_csv()