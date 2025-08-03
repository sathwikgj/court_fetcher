from flask import Flask, render_template, request, g, send_file
import requests
from bs4 import BeautifulSoup
import sqlite3
import io

app = Flask(__name__)
DATABASE = 'court_data.db'

def get_db():
    db = getattr(g, '_database', None)
    if not db:
        db = sqlite3.connect(DATABASE)
        db.execute('''
            CREATE TABLE IF NOT EXISTS queries (
                id INTEGER PRIMARY KEY,
                case_type TEXT,
                case_no TEXT,
                filing_year TEXT,
                fetched_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                raw_html TEXT
            )
        ''')
        db.commit()
        g._database = db
    return db

@app.teardown_appcontext
def close_db(exc):
    db = getattr(g, '_database', None)
    if db:
        db.close()

def fetch_delhi_highcourt(case_type, case_no, filing_year):
    # NOTE: Adjust URL & selectors for the real court site
    url = f'https://delhihighcourt.nic.in/writereaddata/{case_no}'
    resp = requests.get(url)
    db = get_db()
    db.execute(
        'INSERT INTO queries (case_type, case_no, filing_year, raw_html) VALUES (?,?,?,?)',
        (case_type, case_no, filing_year, resp.text)
    )
    db.commit()

    soup = BeautifulSoup(resp.text, 'html.parser')
    parties = soup.select_one('.caseparties').get_text(strip=True)
    dates = [d.get_text(strip=True) for d in soup.select('.casedates')]
    pdf_link = soup.select_one('a[href$=".pdf"]')['href']
    full_pdf = pdf_link if pdf_link.startswith('http') else 'https://delhihighcourt.nic.in' + pdf_link

    return {'parties': parties, 'dates': dates, 'pdf_url': full_pdf}

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        ct = request.form['case_type']
        cn = request.form['case_no']
        fy = request.form['filing_year']
        try:
            data = fetch_delhi_highcourt(ct, cn, fy)
            return render_template('result.html', data=data)
        except Exception as e:
            return render_template('index.html', error=str(e))
    return render_template('index.html')

@app.route('/download')
def download():
    pdf_url = request.args.get('url')
    r = requests.get(pdf_url)
    return send_file(io.BytesIO(r.content),
                     download_name='order.pdf',
                     mimetype='application/pdf')

if __name__ == '__main__':
    app.run(debug=True)
