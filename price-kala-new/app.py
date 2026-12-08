from flask import Flask, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
import re
import os
import asyncio

app = Flask(__name__)

BASALAM_TOKEN = os.environ.get('BASALAM_TOKEN')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/compare', methods=['POST'])
def compare_prices():
    data = request.json
    url1 = data.get('url1')
    url2 = data.get('url2')

    if not url1 or not url2:
        return jsonify({'error': 'لطفاً هر دو لینک را وارد کنید.'}), 400

    try:
        res1 = extract_kala0098(url1)
        res2 = extract_basalam(url2)

        if 'error' in res1:
            return jsonify({'error': f'خطا در سایت اول (کالا ۹۸): {res1["error"]}'}), 500
        if 'error' in res2:
            return jsonify({'error': f'خطا در سایت دوم (باسلام): {res2["error"]}'}), 500

        cheaper_final = 'equal'
        if res1['current_price'] < res2['current_price']: cheaper_final = 'site1'
        elif res2['current_price'] < res1['current_price']: cheaper_final = 'site2'

        cheaper_original = None
        if res1['old_price'] and res2['old_price']:
            if res1['old_price'] < res2['old_price']: cheaper_original = 'site1'
            elif res2['old_price'] < res1['old_price']: cheaper_original = 'site2'
            else: cheaper_original = 'equal'

        return jsonify({
            'site1': res1,
            'site2': res2,
            'cheaper_final': cheaper_final,
            'cheaper_original': cheaper_original
        })

    except Exception as e:
        return jsonify({'error': f'خطای داخلی سرور: {str(e)}'}), 500

def extract_kala0098(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        current_price = None
        old_price = None

        meta_current = soup.find('meta', attrs={'name': 'product_price'})
        if meta_current and meta_current.get('content'):
            digits = re.sub(r'[^\d]', '', meta_current.get('content'))
            if digits: current_price = int(digits)

        meta_old = soup.find('meta', attrs={'name': 'product_old_price'})
        if meta_old and meta_old.get('content'):
            digits = re.sub(r'[^\d]', '', meta_old.get('content'))
            if digits: old_price = int(digits)

        if not current_price:
            return {'error': 'قیمت پیدا نشد.'}
        
        return {'current_price': current_price, 'old_price': old_price}
    except Exception as e:
        return {'error': str(e)}

def extract_basalam(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        html_text = response.text

        # --- روش جدید: جستجوی مستقیم الگوی JSON در متن HTML ---
        # الگوی "price":12345678 و "primaryPrice":12345678

        current_price_rial = None
        old_price_rial = None

        # جستجوی قیمت نهایی
        price_match = re.search(r'"price"\s*:\s*(\d+)', html_text)
        if price_match:
            current_price_rial = int(price_match.group(1))

        # جستجوی قیمت قبلی
        primary_price_match = re.search(r'"primaryPrice"\s*:\s*(\d+)', html_text)
        if primary_price_match:
            old_price_rial = int(primary_price_match.group(1))

        if not current_price_rial:
            return {'error': 'قیمت در صفحه باسلام پیدا نشد.'}

        # تبدیل ریال به تومان
        current_price_toman = int(current_price_rial / 10)
        old_price_toman = int(old_price_rial / 10) if old_price_rial and old_price_rial != current_price_rial else None

        return {'current_price': current_price_toman, 'old_price': old_price_toman}

    except Exception as e:
        return {'error': str(e)}

if __name__ == '__main__':
    app.run(debug=True)
