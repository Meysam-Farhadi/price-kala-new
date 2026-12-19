from flask import Flask, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
import re
import os
import time
import json

app = Flask(__name__)
SHEET_URL = os.environ.get('SHEET_URL')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get-products', methods=['GET'])
def get_products():
    if not SHEET_URL: return jsonify({'error': 'لینک شیت تنظیم نشده'}), 500
    try:
        response = requests.get(SHEET_URL)
        data = response.json()
        products = data[1:] if len(data) > 1 else []
        active_products = [p for p in products if len(p) < 11 or str(p[10]).upper() != 'TRUE']
        return jsonify({'products': active_products})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================
# سیستم تشخیص هوشمند: بر اساس دامنه سایت تصمیم می‌گیرد
# ============================================================
def smart_extract_price(url):
    """تشخیص خودکار نوع سایت و استخراج قیمت"""
    url_lower = url.lower()
    
    if 'kala0098.com' in url_lower:
        return extract_kala0098(url)
    elif 'basalam.com' in url_lower:
        return extract_basalam(url)
    elif 'masterkala.com' in url_lower:
        return extract_masterkala(url)
    else:
        return extract_generic(url)

def extract_kala0098(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        res = requests.get(url, headers=headers, timeout=15)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, 'html.parser')
        
        if "ناموجود" in soup.get_text():
            return None, None, "نامشخص"
            
        current_meta = soup.find('meta', attrs={'name': 'product_price'})
        old_meta = soup.find('meta', attrs={'name': 'product_old_price'})
        current_price = int(re.sub(r'[^\d]', '', current_meta.get('content'))) if current_meta and current_meta.get('content') else None
        old_price = int(re.sub(r'[^\d]', '', old_meta.get('content'))) if old_meta and old_meta.get('content') else None
        
        name_tag = soup.find('h1')
        name = name_tag.get_text(strip=True) if name_tag else "نامشخص"
        
        return current_price, old_price, name
    except:
        return None, None, "نامشخص"

def extract_basalam(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        res = requests.get(url, headers=headers, timeout=15)
        html_text = res.text
        
        if "ناموجود" in html_text:
            return None, None, "نامشخص"
            
        name_match = re.search(r'"name"\s*:\s*"([^"]+)"', html_text)
        name = name_match.group(1) if name_match else "نامشخص"
        current_match = re.search(r'"price"\s*:\s*(\d+)', html_text)
        old_match = re.search(r'"primaryPrice"\s*:\s*(\d+)', html_text)
        current_price = int(int(current_match.group(1)) / 10) if current_match else None
        old_price = int(int(old_match.group(1)) / 10) if old_match else None
        return current_price, old_price, name
    except:
        return None, None, "نامشخص"

def extract_masterkala(url):
    """استخراج قیمت از سایت مسترکالا (masterkala.com)"""
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        res = requests.get(url, headers=headers, timeout=15)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, 'html.parser')
        page_text = soup.get_text()
        
        # تابع کمکی برای تبدیل اعداد فارسی به انگلیسی
        def convert_to_english(text):
            if not text:
                return ''
            text = str(text)
            persian_digits = '۰۱۲۳۴۵۶۷۸۹'
            arabic_digits = '٠١٢٣٤٥٦٧٨٩'
            for i, d in enumerate(persian_digits):
                text = text.replace(d, str(i))
            for i, d in enumerate(arabic_digits):
                text = text.replace(d, str(i))
            return text
        
        # استخراج نام محصول
        name_tag = soup.find('h1')
        name = name_tag.get_text(strip=True) if name_tag else "نامشخص"
        
        # --- استخراج قیمت خط‌خورده (اصلی) ---
        old_price = None
        old_price_div = soup.find('div', class_=lambda x: x and 'line-through' in x)
        if old_price_div:
            old_text = convert_to_english(old_price_div.get_text(strip=True))
            old_digits = re.sub(r'[^\d]', '', old_text)
            if old_digits:
                old_price = int(old_digits)
        
        # --- استخراج قیمت نهایی ---
        current_price = None
        
        # روش اول: تگ <b> با کلاس text-lg
        price_tag = soup.find('b', class_=lambda x: x and 'text-lg' in x)
        if price_tag:
            price_text = convert_to_english(price_tag.get_text(strip=True))
            digits = re.sub(r'[^\d]', '', price_text)
            if digits:
                current_price = int(digits)
        
        # روش دوم: از JSON-LD
        if not current_price:
            for script in soup.find_all('script', type='application/ld+json'):
                try:
                    data = json.loads(script.string)
                    if isinstance(data, dict) and 'offers' in data:
                        offer = data['offers']
                        if isinstance(offer, dict) and 'price' in offer:
                            current_price = int(re.sub(r'[^\d]', '', str(offer['price'])))
                            break
                except:
                    pass
        
        # روش سوم: جستجوی div/span با کلاس‌های قیمت نهایی
        if not current_price:
            for cls in ['text-lg', 'font-bold', 'text-xl', 'price', 'final-price']:
                price_tag = soup.find('div', class_=re.compile(cls))
                if price_tag:
                    price_text = convert_to_english(price_tag.get_text(strip=True))
                    digits = re.sub(r'[^\d]', '', price_text)
                    if digits:
                        current_price = int(digits)
                        break
        
        # روش چهارم: جستجوی متا تگ
        if not current_price:
            meta_price = soup.find('meta', property='product:price:amount') or \
                         soup.find('meta', attrs={'name': 'product_price'})
            if meta_price and meta_price.get('content'):
                current_price = int(re.sub(r'[^\d]', '', convert_to_english(meta_price.get('content'))))
        
        # روش پنجم: از متن صفحه
        if not current_price:
            page_text_en = convert_to_english(page_text)
            price_matches = re.findall(r'([\d,]+)\s*تومان', page_text_en)
            if price_matches:
                numbers = [int(re.sub(r'[^\d]', '', p)) for p in price_matches if re.sub(r'[^\d]', '', p)]
                if numbers:
                    if old_price:
                        numbers = [n for n in numbers if n != old_price]
                    if numbers:
                        numbers.sort()
                        current_price = numbers[0]
        
        # --- اعتبارسنجی قیمت ---
        # اگر قیمت از 100 میلیارد بیشتر بود، یعنی اشتباه است
        if current_price and current_price > 100000000000:
            current_price = None
        if old_price and old_price > 100000000000:
            old_price = None
        
        # --- تشخیص ناموجودی بر اساس قیمت ---
        if not current_price or current_price == 0:
            return None, None, name
        
        # اگر قیمت خط‌خورده با قیمت نهایی برابر بود، یعنی تخفیف ندارد
        if old_price and current_price:
            if old_price == current_price:
                old_price = None
        
        # اگر قیمت خط‌خورده وجود نداشت، از قیمت نهایی استفاده کن
        if not old_price and current_price:
            old_price = current_price
        
        return current_price, old_price, name
    except Exception as e:
        print(f"Error in masterkala: {e}")
        return None, None, "نامشخص"

def extract_generic(url):
    """روش عمومی برای سایت‌های ناشناخته"""
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        res = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        
        if "ناموجود" in soup.get_text() or "ناموجود" in res.text:
            return None, None, "نامشخص"
        
        price = None
        old_price = None
        
        meta_price = soup.find('meta', property='product:price:amount') or \
                     soup.find('meta', attrs={'name': 'product_price'}) or \
                     soup.find('meta', attrs={'name': 'price'})
        if meta_price and meta_price.get('content'):
            price = int(re.sub(r'[^\d]', '', meta_price.get('content')))
        
        meta_old = soup.find('meta', property='product:original_price:amount') or \
                   soup.find('meta', attrs={'name': 'product_old_price'})
        if meta_old and meta_old.get('content'):
            old_price = int(re.sub(r'[^\d]', '', meta_old.get('content')))
        
        if not price:
            for script in soup.find_all('script', type='application/ld+json'):
                try:
                    data = json.loads(script.string)
                    if 'offers' in data and 'price' in data['offers']:
                        price = int(re.sub(r'[^\d]', '', str(data['offers']['price'])))
                        break
                except:
                    pass
        
        name_tag = soup.find('h1')
        name = name_tag.get_text(strip=True) if name_tag else "نامشخص"
        
        return price, old_price, name
    except:
        return None, None, "نامشخص"

# ============================================================
# API های اصلی
# ============================================================

@app.route('/compare', methods=['POST'])
def compare_prices():
    data = request.json
    url1 = data.get('url1')
    url2 = data.get('url2')
    if not url1 or not url2: return jsonify({'error': 'لطفاً هر دو لینک را وارد کنید.'}), 400
    try:
        p1_current, p1_old, name1 = smart_extract_price(url1)
        p2_current, p2_old, name2 = smart_extract_price(url2)
        
        is_unavailable = (p1_current is None or p1_current == 0) or (p2_current is None or p2_current == 0)
        status = 'ناموجود' if is_unavailable else 'جدید'
        
        if SHEET_URL:
            payload = {
                'action': 'add', 'name': name1 if name1 != "نامشخص" else name2, 
                'site1': url1, 'price1_current': p1_current if p1_current else 0, 'price1_old': p1_old if p1_old else 0,
                'site2': url2, 'price2_current': p2_current if p2_current else 0, 'price2_old': p2_old if p2_old else 0, 
                'status': status
            }
            requests.post(SHEET_URL, json=payload)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': f'خطای داخلی: {str(e)}'}), 500

@app.route('/update-product', methods=['POST'])
def update_product():
    data = request.json
    url1 = data['url1']
    url2 = data['url2']
    row_index = data['rowIndex']
    old_status = data.get('old_status', '')
    
    try:
        p1_current, p1_old, name1 = smart_extract_price(url1)
        p2_current, p2_old, name2 = smart_extract_price(url2)
        
        is_unavailable_now = (p1_current is None or p1_current == 0) or (p2_current is None or p2_current == 0)
        status_for_sheet = "ناموجود" if is_unavailable_now else "بروزرسانی"
        
        if is_unavailable_now:
            if old_status == 'ناموجود':
                display_status = "همچنان ناموجود"
            else:
                display_status = "ناموجود شد"
        else:
            old_p1 = data.get('old_p1_current', 0)
            if p1_current and old_p1 and int(p1_current) != int(old_p1):
                display_status = "افزایش" if int(p1_current) > int(old_p1) else "کاهش"
            else:
                display_status = "بدون تغییر"

        if SHEET_URL:
            payload = {
                'action': 'update', 'rowIndex': row_index, 'name': name1 if name1 != "نامشخص" else name2, 
                'price1_current': p1_current if p1_current else 0, 'price1_old': p1_old if p1_old else 0, 
                'price2_current': p2_current if p2_current else 0, 'price2_old': p2_old if p2_old else 0,
                'status': status_for_sheet
            }
            requests.post(SHEET_URL, json=payload)
        return jsonify({'status': 'ok', 'new_status': display_status, 'sheet_status': status_for_sheet})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/delete-product', methods=['POST'])
def delete_product():
    data = request.json
    row_index = data['rowIndex']
    try:
        if SHEET_URL:
            payload = {'action': 'delete', 'rowIndex': row_index}
            requests.post(SHEET_URL, json=payload)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/update-all', methods=['POST'])
def update_all():
    if not SHEET_URL: return jsonify({'error': 'لینک شیت تنظیم نشده'}), 500
    try:
        response = requests.get(SHEET_URL)
        data = response.json()
        products = data[1:] if len(data) > 1 else []
        active_products = [p for p in products if len(p) < 11 or str(p[10]).upper() != 'TRUE']
        results = []
        changed_count = 0
        
        for i, p in enumerate(active_products):
            row_index = p[-1] if len(p) > 0 else None
            url1 = p[1]
            url2 = p[4]
            old_status = p[7] if len(p) > 7 else ''
            old_p1 = p[2] if len(p) > 2 else 0
            
            try:
                p1_current, p1_old, name1 = smart_extract_price(url1)
                p2_current, p2_old, name2 = smart_extract_price(url2)
                
                is_unavailable_now = (p1_current is None or p1_current == 0) or (p2_current is None or p2_current == 0)
                status_for_sheet = "ناموجود" if is_unavailable_now else "بروزرسانی"
                
                if is_unavailable_now:
                    if old_status != 'ناموجود':
                        changed_count += 1
                else:
                    if p1_current and old_p1 and int(p1_current) != int(old_p1):
                        changed_count += 1

                payload = {
                    'action': 'update', 'rowIndex': row_index, 'name': name1 if name1 != "نامشخص" else name2, 
                    'price1_current': p1_current if p1_current else 0, 'price1_old': p1_old if p1_old else 0, 
                    'price2_current': p2_current if p2_current else 0, 'price2_old': p2_old if p2_old else 0, 
                    'status': status_for_sheet
                }
                requests.post(SHEET_URL, json=payload)
                results.append({'row': row_index, 'status': 'success'})
                time.sleep(1) 
            except Exception as e:
                results.append({'row': row_index, 'status': 'error', 'message': str(e)})
        return jsonify({'status': 'completed', 'results': results, 'changed_count': changed_count})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/update-selected', methods=['POST'])
def update_selected():
    data = request.json
    selected_rows = data.get('rows', [])
    
    if not SHEET_URL: return jsonify({'error': 'لینک شیت تنظیم نشده'}), 500
    if not selected_rows: return jsonify({'error': 'هیچ محصولی انتخاب نشده است.'}), 400

    try:
        response = requests.get(SHEET_URL)
        data_sheet = response.json()
        products = data_sheet[1:] if len(data_sheet) > 1 else []
        active_products = [p for p in products if len(p) < 11 or str(p[10]).upper() != 'TRUE']
        
        results = []
        changed_count = 0
        
        for p in active_products:
            row_index = p[-1] if len(p) > 0 else None
            if row_index not in selected_rows:
                continue
            
            url1 = p[1]
            url2 = p[4]
            old_status = p[7] if len(p) > 7 else ''
            old_p1 = p[2] if len(p) > 2 else 0
            
            try:
                p1_current, p1_old, name1 = smart_extract_price(url1)
                p2_current, p2_old, name2 = smart_extract_price(url2)
                
                is_unavailable_now = (p1_current is None or p1_current == 0) or (p2_current is None or p2_current == 0)
                status_for_sheet = "ناموجود" if is_unavailable_now else "بروزرسانی"
                
                if is_unavailable_now:
                    if old_status != 'ناموجود':
                        changed_count += 1
                else:
                    if p1_current and old_p1 and int(p1_current) != int(old_p1):
                        changed_count += 1

                payload = {
                    'action': 'update', 'rowIndex': row_index, 'name': name1 if name1 != "نامشخص" else name2, 
                    'price1_current': p1_current if p1_current else 0, 'price1_old': p1_old if p1_old else 0, 
                    'price2_current': p2_current if p2_current else 0, 'price2_old': p2_old if p2_old else 0, 
                    'status': status_for_sheet
                }
                requests.post(SHEET_URL, json=payload)
                results.append({'row': row_index, 'status': 'success'})
                time.sleep(1) 
            except Exception as e:
                results.append({'row': row_index, 'status': 'error', 'message': str(e)})
                
        return jsonify({'status': 'completed', 'results': results, 'changed_count': changed_count})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
