import time
import pandas as pd
import os
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
# --- THÊM 2 DÒNG NÀY ĐỂ TỰ ĐỘNG CÀI DRIVER ---
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# --- 1. CẤU HÌNH DANH SÁCH CẦN CÀO ---
TARGET_BRANDS = [
    'HP', 'Lenovo', 'Dell', 'ASUS', 'Acer', 
    'MSI', 'LG', 'Samsung', 'Alienware', 'Microsoft', 
    'Apple', 'Gigabyte', 'Panasonic', 'AORUS', 'Razer', 
    'Intel', 'Gainward', 'Dynabook', 'Google', 'Toshiba', 'Zotac'
]

TARGET_PRICES = [
    'Under $500', '$500 - $800', '$800 - $1200', '$1200 - $1500', 'Over $1500'
]

# --- 2. KHỞI TẠO DRIVER (ĐÃ NÂNG CẤP AUTO-UPDATE) ---
options = webdriver.ChromeOptions()
# options.add_argument("--headless=new") # Bỏ comment nếu muốn chạy ẩn
options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option('useAutomationExtension', False)
options.add_argument("--disable-blink-features=AutomationControlled")

# Tắt tải ảnh để nhẹ máy
prefs = {"profile.managed_default_content_settings.images": 2}
options.add_experimental_option("prefs", prefs)

# --- SỬA LẠI ĐOẠN KHỞI TẠO NÀY ---
print(">> Dang cai dat Driver...")
service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)
driver.maximize_window()
wait = WebDriverWait(driver, 15)

collected_data = []
output_raw = 'LINKS_RAW_BACKUP.csv' # File lưu tạm

# --- 3. CÁC HÀM HỖ TRỢ ---
def click_facet(text_val):
    """Click vào bộ lọc bên trái (Hãng/Giá)"""
    try:
        xpath = f"//span[contains(@class, 'sui-multi-checkbox-facet__input-text') and contains(text(), '{text_val}')]"
        elem = wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", elem)
        time.sleep(0.5)
        elem.click()
        return True
    except:
        return False

def force_url_size_100():
    """Hack URL để hiển thị 100 máy/trang"""
    try:
        url = driver.current_url
        if "size=n_100_n" not in url:
            sep = "&" if "?" in url else "?"
            new_url = url.replace("size=n_30_n", "size=n_100_n") if "size=n_30_n" in url else f"{url}{sep}size=n_100_n"
            driver.get(new_url)
            time.sleep(3)
    except: pass

# --- 4. CHƯƠNG TRÌNH CHÍNH ---
print("--- BAT DAU GIAI DOAN 1: LINKS & DISCOUNT ---")

try:
    for brand in TARGET_BRANDS:
        for price in TARGET_PRICES:
            print(f"\n>> Dang xu ly: {brand} | {price}")
            
            # Reset về trang chủ specs để xóa bộ lọc cũ
            driver.get("https://laptopmedia.com/specs/")
            
            # A. Click bộ lọc
            if not click_facet(brand): 
                print(f"   -> {brand} khong co may (bo qua).")
                continue
            time.sleep(1)
            
            if not click_facet(price):
                print(f"   -> {price} khong co may (bo qua).")
                continue
            time.sleep(2)
            
            # B. Hack hiển thị 100 máy
            force_url_size_100()
            
            # C. Duyệt qua các trang (Pagination)
            page = 1
            while True:
                print(f"   + Trang {page}...", end="\r")
                
                try:
                    # Chờ nút giá xuất hiện (dấu hiệu trang đã load xong)
                    try:
                        wait.until(EC.presence_of_element_located((By.CLASS_NAME, "priceBtn")))
                    except:
                        print("   -> Khong co may nao (hoac loi load).")
                        break

                    # --- CORE LOGIC: CHIẾN THUẬT MỎ NEO (ANCHOR STRATEGY) ---
                    price_boxes = driver.find_elements(By.CLASS_NAME, "priceBtn")
                    
                    if not price_boxes: break

                    count_added = 0
                    for price_box in price_boxes:
                        try:
                            # 1. XỬ LÝ GIÁ & DISCOUNT (Tại chỗ)
                            discount = "0%"
                            current_price = "N/A"
                            
                            # Lấy Discount (Thẻ đỏ)
                            try:
                                disc_elem = price_box.find_element(By.CSS_SELECTOR, ".text-red-700")
                                discount = disc_elem.text
                            except: discount = "0%"

                            # Lấy Giá (Slicing Fix: Cắt chuỗi thay vì Replace)
                            try:
                                price_elem = price_box.find_element(By.CSS_SELECTOR, ".text-lm-darkBlue")
                                price_raw = price_elem.text.strip()
                                try:
                                    sup_elem = price_elem.find_element(By.TAG_NAME, "sup")
                                    sup_txt = sup_elem.text
                                    if len(sup_txt) > 0:
                                        main_price = price_raw[:-len(sup_txt)] # Cắt đuôi
                                        current_price = f"{main_price}.{sup_txt}"
                                    else:
                                        current_price = price_raw
                                except:
                                    current_price = price_raw
                            except:
                                current_price = "N/A"

                            # 2. LEO LÊN CHA (<li>) -> TÌM SANG LINK (<a>)
                            card_li = price_box.find_element(By.XPATH, "./..")
                            link_tag = card_li.find_element(By.TAG_NAME, "a")
                            url = link_tag.get_attribute("href")
                            
                            try:
                                name = link_tag.find_element(By.TAG_NAME, "h2").text
                            except:
                                name = link_tag.text

                            # 3. LƯU DỮ LIỆU
                            collected_data.append({
                                'Brand': brand,
                                'Price_Range': price,
                                'Name': name,
                                'Price': current_price,
                                'Discount': discount,
                                'Url': url
                            })
                            count_added += 1

                        except: continue # Bỏ qua item lỗi

                    # print(f"   -> Da lay {count_added} may.")

                except Exception as e:
                    print(f"   -> Loi quet trang: {e}")
                    break

                # D. Backup dữ liệu ngay lập tức
                if len(collected_data) > 0:
                    pd.DataFrame(collected_data).to_csv(output_raw, index=False)

                # E. Sang trang tiếp theo
                try:
                    next_btn = driver.find_element(By.CSS_SELECTOR, "li.rc-pagination-next")
                    if "disabled" in next_btn.get_attribute("class") or next_btn.get_attribute("aria-disabled") == "true":
                        break
                    
                    # Scroll xuống nút Next để click (tránh bị quảng cáo che)
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_btn)
                    time.sleep(1)
                    next_btn.click()
                    time.sleep(3)
                    page += 1
                except:
                    break # Hết trang

except KeyboardInterrupt:
    print("\n(!) Ban da dung chuong trinh.")

finally:
    driver.quit()
    if collected_data:
        # Xử lý kết quả cuối cùng
        df = pd.DataFrame(collected_data)
        # Xóa trùng lặp dựa trên URL
        df_final = df.drop_duplicates(subset=['Url'])
        
        output_final = 'LAPTOP_LINKS_DISCOUNT_FINAL.csv'
        df_final.to_csv(output_final, index=False, encoding='utf-8-sig')
        
        print(f"\n========================================")
        print(f"HOAN THANH GIAI DOAN 1!")
        print(f"Tong so link thu thap: {len(df_final)}")
        print(f"File ket qua: {output_final}")
        print(f"========================================")
    else:
        print("Khong thu thap duoc du lieu nao.")