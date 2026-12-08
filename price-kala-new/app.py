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
        
        current_price = None
        old_price = None

        # خواندن قیمت نهایی از متا تگ product_price
        meta_current = soup.find('meta', attrs={'name': 'product_price'})
        if meta_current and meta_current.get('content'):
            digits = re.sub(r'[^\d]', '', meta_current.get('content'))
            if digits:
                current_price = int(digits)

        # خواندن قیمت قبلی از متا تگ product_old_price
        meta_old = soup.find('meta', attrs={'name': 'product_old_price'})
        if meta_old and meta_old.get('content'):
            digits = re.sub(r'[^\d]', '', meta_old.get('content'))
            if digits:
                old_price = int(digits)

        # اگر قیمت نهایی پیدا نشد، خطا بده
        if not current_price:
            return jsonify({'error': 'قیمت در صفحه پیدا نشد. لطفاً لینک را بررسی کنید.'}), 404

        # برگرداندن داده‌ها با نام‌های هماهنگ با جاوااسکریپت
        return jsonify({
            'current_price': current_price,
            'old_price': old_price,
            'url': url
        })

    except requests.exceptions.RequestException as e:
        return jsonify({'error': 'خطا در ارتباط با سایت مقصد. لطفاً لینک را بررسی کنید.'}), 500
    except Exception as e:
        return jsonify({'error': f'خطای داخلی سرور: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True)
