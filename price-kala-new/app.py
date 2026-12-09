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

# تابع برای استخراج نام محصول از کالا 98
def get_kala_name(soup):
    try:
        # تلاش برای خواندن از تگ h1
        title_tag = soup.find('h1')
        if title_tag:
            return title_tag.get_text(strip=True)
        # اگر h1 نبود، از title صفحه بخوان
        if soup.title:
            return soup.title.get_text(strip=True)
        return "نامشخص"
    except:
        return "نامشخص"

@app.route('/get-products', methods=['GET'])
def get_products():
    if not SHEET_URL: return jsonify({'error': 'لینک شیت تنظیم نشده'}), 500
    try:
        response = requests.get(SHEET_URL)
        data = response.json()
        products = data[1:] if len(data) > 1 else [] # حذف هدر
        return jsonify({'products': products})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/add-product', methods=['POST'])
def add_product():
    data = request.json
    url1 = data['url1']
    url2 = data['url2']

    try:
        # 1. استخراج اطلاعات کالا 98 (قیمت و نام)
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        res1 = requests.get(url1, headers=headers, timeout=15)
        soup1 = BeautifulSoup(res1.text, 'html.parser')
        
        product_name = get_kala_name(soup1)
        
        current1_meta = soup1.find('meta', attrs={'name': 'product_price'})
        old1_meta = soup1.find('meta', attrs={'name': 'product_old_price'})
        
        price1_current = int(re.sub(r'[^\d]', '', current1_meta.get('content'))) if current1_meta and current1_meta.get('content') else ''
        price1_old = int(re.sub(r'[^\d]', '', old1_meta.get('content'))) if old1_meta and old1_meta.get('content') else ''

        # 2. استخراج اطلاعات باسلام
        res2 = requests.get(url2, headers=headers, timeout=15)
        html_text2 = res2.text
        price2_match = re.search(r'"price"\s*:\s*(\d+)', html_text2)
        primary2_match = re.search(r'"primaryPrice"\s*:\s*(\d+)', html_text2)
        
        price2_current = int(int(price2_match.group(1)) / 10) if price2_match else ''
        price2_old = int(int(primary2_match.group(1)) / 10) if primary2_match else ''

        # 3. ذخیره در شیت
        payload = {
            'action': 'add',
            'name': product_name,
            'site1': url1,
            'price1_current': price1_current,
            'price1_old': price1_old,
            'site2': url2,
            'price2_current': price2_current,
            'price2_old': price2_old
        }
        requests.post(SHEET_URL, json=payload)

        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/update-product', methods=['POST'])
def update_product():
    data = request.json
    url1 = data['url1']
    url2 = data['url2']
    row_index = data['rowIndex']

    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        
        # استخراج مجدد قیمت‌های کالا 98
        res1 = requests.get(url1, headers=headers, timeout=15)
        soup1 = BeautifulSoup(res1.text, 'html.parser')
        current1_meta = soup1.find('meta', attrs={'name': 'product_price'})
        old1_meta = soup1.find('meta', attrs={'name': 'product_old_price'})
        price1_current = int(re.sub(r'[^\d]', '', current1_meta.get('content'))) if current1_meta and current1_meta.get('content') else ''
        price1_old = int(re.sub(r'[^\d]', '', old1_meta.get('content'))) if old1_meta and old1_meta.get('content') else ''

        # استخراج مجدد قیمت‌های باسلام
        res2 = requests.get(url2, headers=headers, timeout=15)
        html_text2 = res2.text
        price2_match = re.search(r'"price"\s*:\s*(\d+)', html_text2)
        primary2_match = re.search(r'"primaryPrice"\s*:\s*(\d+)', html_text2)
        price2_current = int(int(price2_match.group(1)) / 10) if price2_match else ''
        price2_old = int(int(primary2_match.group(1)) / 10) if primary2_match else ''

        # به‌روزرسانی در شیت
        payload = {
            'action': 'update',
            'rowIndex': row_index,
            'price1_current': price1_current,
            'price1_old': price1_old,
            'price2_current': price2_current,
            'price2_old': price2_old
        }
        requests.post(SHEET_URL, json=payload)

        return jsonify({
            'price1_current': price1_current, 'price1_old': price1_old,
            'price2_current': price2_current, 'price2_old': price2_old
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
