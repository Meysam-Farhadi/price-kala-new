from flask import Flask, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
import re

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get-price', methods=['POST'])
def get_price():
    data = request.json
    url = data.get('url')
    if not url:
        return jsonify({'error': 'لینک ارسال نشد'}), 400

    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # --- روش اول و اصلی: خواندن از متا تگ product_price ---
        meta_price = soup.find('meta', attrs={'name': 'product_price'})
        
        if meta_price and meta_price.get('content'):
            price_text = meta_price.get('content')
            # اطمینان از اینکه فقط عدد است
            digits = re.sub(r'[^\d]', '', price_text)
            if digits:
                return jsonify({'price': int(digits), 'url': url})

        # --- روش دوم: جستجوی کلاس‌های استاندارد ووکامرس (به عنوان پشتیبان) ---
        price_element = soup.select_one('.price ins .woocommerce-Price-amount bdi') or \
                        soup.select_one('.price .woocommerce-Price-amount bdi') or \
                        soup.select_one('.summary .price')
        
        if price_element:
            price_text = price_element.text
            # تبدیل اعداد فارسی به انگلیسی
            price_text = price_text.replace('۰', '0').replace('۱', '1').replace('۲', '2').replace('۳', '3').replace('۴', '4').replace('۵', '5').replace('۶', '6').replace('۷', '7').replace('۸', '8').replace('۹', '9')
            digits = re.sub(r'[^\d]', '', price_text)
            if digits:
                return jsonify({'price': int(digits), 'url': url})

        return jsonify({'error': 'قیمت در صفحه پیدا نشد. لطفاً لینک را بررسی کنید.'}), 404

    except requests.exceptions.RequestException as e:
        return jsonify({'error': 'خطا در ارتباط با سایت مقصد. لطفاً لینک را بررسی کنید.'}), 500
    except Exception as e:
        return jsonify({'error': f'خطای داخلی سرور: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True)
