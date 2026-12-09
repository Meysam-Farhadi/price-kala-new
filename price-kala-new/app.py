from flask import Flask, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
import re
import os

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
        return jsonify({'products': products})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def extract_kala_data(url):
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
    res = requests.get(url, headers=headers, timeout=15)
    res.raise_for_status()
    soup = BeautifulSoup(res.text, 'html.parser')
    
    current_meta = soup.find('meta', attrs={'name': 'product_price'})
    old_meta = soup.find('meta', attrs={'name': 'product_old_price'})
    
    current_price = int(re.sub(r'[^\d]', '', current_meta.get('content'))) if current_meta and current_meta.get('content') else None
    old_price = int(re.sub(r'[^\d]', '', old_meta.get('content'))) if old_meta and old_meta.get('content') else None
    
    return current_price, old_price

def extract_basalam_data(url):
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
    res = requests.get(url, headers=headers, timeout=15)
    html_text = res.text
    
    # استخراج نام محصول از JSON باسلام
    name_match = re.search(r'"name"\s*:\s*"([^"]+)"', html_text)
    name = name_match.group(1) if name_match else "نامشخص"
    
    current_match = re.search(r'"price"\s*:\s*(\d+)', html_text)
    old_match = re.search(r'"primaryPrice"\s*:\s*(\d+)', html_text)
    
    current_price = int(int(current_match.group(1)) / 10) if current_match else None
    old_price = int(int(old_match.group(1)) / 10) if old_match else None
    
    return name, current_price, old_price

@app.route('/compare', methods=['POST'])
def compare_prices():
    data = request.json
    url1 = data.get('url1')
    url2 = data.get('url2')

    if not url1 or not url2:
        return jsonify({'error': 'لطفاً هر دو لینک را وارد کنید.'}), 400

    try:
        p1_current, p1_old = extract_kala_data(url1)
        name2, p2_current, p2_old = extract_basalam_data(url2)

        if p1_current is None or p2_current is None:
            return jsonify({'error': 'قیمت در یکی از سایت‌ها پیدا نشد.'}), 500

        # مقایسه قیمت نهایی
        cheaper = 'equal'
        if p1_current < p2_current: cheaper = 'site1'
        elif p2_current < p1_current: cheaper = 'site2'

        # ذخیره در شیت (فقط نام، لینک‌ها و قیمت اصلی باسلام)
        if SHEET_URL:
             price2_old_to_save = p2_old if p2_old is not None else ''
            
            payload = {
                'action': 'add',
                'name': name2,
                'site1': url1,
                'site2': url2,
                'price2_old': price2_old_to_save
            }
            print("SENDING TO SHEET:", payload) # این خط را اضافه کنید
            requests.post(SHEET_URL, json=payload)

        return jsonify({
            'name': name2,
            'site1': {'current': p1_current, 'old': p1_old},
            'site2': {'current': p2_current, 'old': p2_old},
            'cheaper': cheaper
        })

    except Exception as e:
        return jsonify({'error': f'خطای داخلی سرور: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True)
