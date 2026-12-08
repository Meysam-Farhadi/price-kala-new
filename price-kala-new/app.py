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
        
        # 1. تلاش برای پیدا کردن قیمت با کلاس‌های استاندارد ووکامرس
        price_element = soup.select_one('.price ins .woocommerce-Price-amount bdi') or \
                        soup.select_one('.price .woocommerce-Price-amount bdi') or \
                        soup.select_one('.summary .price') or \
                        soup.select_one('.price')

        price_text = None

        if price_element:
            price_text = price_element.text
        else:
            # 2. اگر پیدا نشد، کل متن‌های صفحه را جستجو کن
            # به دنبال متن‌هایی بگرد که شامل "قیمت" هستند و عدد دارند
            for tag in soup.find_all(['span', 'div', 'p', 'bdi', 'ins']):
                text = tag.get_text(strip=True)
                if 'قیمت' in text and any(char.isdigit() for char in text):
                    price_text = text
                    break
                
            # 3. اگر هنوز پیدا نشد، بزرگ‌ترین عدد صفحه را بگیر (به عنوان آخرین راه‌حل)
            if not price_text:
                all_text = soup.get_text()
                numbers = re.findall(r'[\d,]{4,}', all_text)
                if numbers:
                    price_text = max(numbers, key=lambda x: int(x.replace(',', '')))

        if not price_text:
            return jsonify({'error': 'قیمت در صفحه پیدا نشد. ممکن است لینک اشتباه باشد یا سایت ساختارش را تغییر داده باشد.'}), 404

        # تبدیل اعداد فارسی به انگلیسی
        price_text = price_text.replace('۰', '0').replace('۱', '1').replace('۲', '2').replace('۳', '3').replace('۴', '4').replace('۵', '5').replace('۶', '6').replace('۷', '7').replace('۸', '8').replace('۹', '9')
        
        # فقط اعداد را نگه دار
        digits = re.sub(r'[^\d]', '', price_text)
        
        if not digits:
            return jsonify({'error': 'فرمت قیمت قابل خواندن نبود.'}), 400

        return jsonify({'price': int(digits), 'url': url})

    except requests.exceptions.RequestException as e:
        return jsonify({'error': 'خطا در ارتباط با سایت مقصد. لطفاً لینک را بررسی کنید.'}), 500
    except Exception as e:
        return jsonify({'error': f'خطای داخلی سرور: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True)
