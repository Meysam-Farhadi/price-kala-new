from flask import Flask, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
import re
import os
import time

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
        # فیلتر کردن محصولاتی که حذف نشده‌اند (ستون K = FALSE)
        active_products = [p for p in products if len(p) < 11 or str(p[10]).upper() != 'TRUE']
        return jsonify({'products': active_products})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def extract_kala_data(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        res = requests.get(url, headers=headers, timeout=15)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, 'html.parser')
        current_meta = soup.find('meta', attrs={'name': 'product_price'})
        old_meta = soup.find('meta', attrs={'name': 'product_old_price'})
        current_price = int(re.sub(r'[^\d]', '', current_meta.get('content'))) if current_meta and current_meta.get('content') else None
        old_price = int(re.sub(r'[^\d]', '', old_meta.get('content'))) if old_meta and old_meta.get('content') else None
        return current_price, old_price
    except:
        return None, None

def extract_basalam_data(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        res = requests.get(url, headers=headers, timeout=15)
        html_text = res.text
        name_match = re.search(r'"name"\s*:\s*"([^"]+)"', html_text)
        name = name_match.group(1) if name_match else "نامشخص"
        current_match = re.search(r'"price"\s*:\s*(\d+)', html_text)
        old_match = re.search(r'"primaryPrice"\s*:\s*(\d+)', html_text)
        current_price = int(int(current_match.group(1)) / 10) if current_match else None
        old_price = int(int(old_match.group(1)) / 10) if old_match else None
        return name, current_price, old_price
    except:
        return "نامشخص", None, None

@app.route('/compare', methods=['POST'])
def compare_prices():
    data = request.json
    url1 = data.get('url1')
    url2 = data.get('url2')
    if not url1 or not url2: return jsonify({'error': 'لطفاً هر دو لینک را وارد کنید.'}), 400
    try:
        p1_current, p1_old = extract_kala_data(url1)
        name2, p2_current, p2_old = extract_basalam_data(url2)
        
        is_unavailable = (p1_current is None or p1_current == 0) or (p2_current is None or p2_current == 0)
        status = 'ناموجود' if is_unavailable else 'جدید'
        
        if SHEET_URL:
            payload = {
                'action': 'add', 'name': name2, 'site1': url1, 'price1_current': p1_current if p1_current else 0, 'price1_old': p1_old if p1_old else 0,
                'site2': url2, 'price2_current': p2_current if p2_current else 0, 'price2_old': p2_old if p2_old else 0, 'status': status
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
    manual_old = data.get('manual_old') # قیمت دستی قبل از تخفیف
    manual_new = data.get('manual_new') # قیمت دستی بعد از تخفیف
    
    try:
        p1_current, p1_old = extract_kala_data(url1)
        name2, p2_current, p2_old = extract_basalam_data(url2)
        
        is_unavailable = (p1_current is None or p1_current == 0) or (p2_current is None or p2_current == 0)
        
        if is_unavailable:
            status = "ناموجود"
        else:
            # مقایسه قیمت جدید (p1_current) با قیمت دستی بعد از تخفیف (manual_new)
            if manual_new and str(manual_new).strip() != '':
                try:
                    m_new = int(float(str(manual_new).replace(',', '')))
                    if p1_current > m_new: status = "افزایش"
                    elif p1_current < m_new: status = "کاهش"
                    else: status = "بدون تغییر"
                except:
                    status = "بدون تغییر"
            else:
                status = "بدون تغییر"

        if SHEET_URL:
            payload = {
                'action': 'update', 'rowIndex': row_index, 'name': name2, 
                'price1_current': p1_current if p1_current else 0, 'price1_old': p1_old if p1_old else 0, 
                'price2_current': p2_current if p2_current else 0, 'price2_old': p2_old if p2_old else 0,
                'status': status
            }
            requests.post(SHEET_URL, json=payload)
        return jsonify({'status': 'ok', 'new_status': status})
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
        for i, p in enumerate(active_products):
            row_index = p[11] if len(p) > 11 else p[8] # ایندکس ممکن است تغییر کرده باشد
            url1 = p[1]
            url2 = p[4]
            manual_new = p[9] if len(p) > 9 else None # ستون J
            
            try:
                p1_current, p1_old = extract_kala_data(url1)
                name2, p2_current, p2_old = extract_basalam_data(url2)
                
                is_unavailable = (p1_current is None or p1_current == 0) or (p2_current is None or p2_current == 0)
                
                if is_unavailable:
                    status = "ناموجود"
                else:
                    if manual_new and str(manual_new).strip() != '':
                        try:
                            m_new = int(float(str(manual_new).replace(',', '')))
                            if p1_current > m_new: status = "افزایش"
                            elif p1_current < m_new: status = "کاهش"
                            else: status = "بدون تغییر"
                        except:
                            status = "بدون تغییر"
                    else:
                        status = "بدون تغییر"

                payload = {
                    'action': 'update', 'rowIndex': row_index, 'name': name2, 
                    'price1_current': p1_current if p1_current else 0, 'price1_old': p1_old if p1_old else 0, 
                    'price2_current': p2_current if p2_current else 0, 'price2_old': p2_old if p2_old else 0, 'status': status
                }
                requests.post(SHEET_URL, json=payload)
                results.append({'row': row_index, 'status': 'success'})
                time.sleep(1) 
            except Exception as e:
                results.append({'row': row_index, 'status': 'error', 'message': str(e)})
        return jsonify({'status': 'completed', 'results': results})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
