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
        for i, p in enumerate(products):
            p.append(i) # اضافه کردن شماره ردیف
        return jsonify({'products': products})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/add-product', methods=['POST'])
def add_product():
    data = request.json
    try:
        payload = {'action': 'add', 'site1': data['url1'], 'site2': data['url2'], 'name': data.get('name', '')}
        requests.post(SHEET_URL, json=payload)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/compare-one', methods=['POST'])
def compare_one():
    data = request.json
    url1 = data['url1']
    url2 = data['url2']
    row_index = data['rowIndex']

    try:
        res1 = extract_kala0098(url1)
        res2 = extract_basalam(url2)

        cheaper = "نامشخص"
        if 'error' not in res1 and 'error' not in res2:
            if res1['current_price'] < res2['current_price']: cheaper = "کالا ۹۸"
            elif res2['current_price'] < res1['current_price']: cheaper = "باسلام"
            else: cheaper = "برابر"

        # ذخیره در شیت
        payload = {
            'action': 'update',
            'rowIndex': row_index,
            'price1_current': res1.get('current_price', ''),
            'price1_old': res1.get('old_price', ''),
            'price2_current': res2.get('current_price', ''),
            'price2_old': res2.get('old_price', ''),
            'cheaper': cheaper
        }
        requests.post(SHEET_URL, json=payload)

        return jsonify({'site1': res1, 'site2': res2, 'cheaper': cheaper})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def extract_kala0098(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        current = soup.find('meta', attrs={'name': 'product_price'})
        old = soup.find('meta', attrs={'name': 'product_old_price'})
        
        cp = int(re.sub(r'[^\d]', '', current.get('content'))) if current and current.get('content') else None
        op = int(re.sub(r'[^\d]', '', old.get('content'))) if old and old.get('content') else None
        
        if not cp: return {'error': 'قیمت پیدا نشد'}
        return {'current_price': cp, 'old_price': op}
    except Exception as e:
        return {'error': str(e)}

def extract_basalam(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        html_text = response.text
        
        current = re.search(r'"price"\s*:\s*(\d+)', html_text)
        old = re.search(r'"primaryPrice"\s*:\s*(\d+)', html_text)
        
        cp = int(int(current.group(1)) / 10) if current else None
        op = int(int(old.group(1)) / 10) if old else None
        
        if not cp: return {'error': 'قیمت پیدا نشد'}
        return {'current_price': cp, 'old_price': op}
    except Exception as e:
        return {'error': str(e)}

if __name__ == '__main__':
    app.run(debug=True)
