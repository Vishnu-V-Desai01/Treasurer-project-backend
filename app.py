import os
import tempfile
from flask import Flask, request, send_file, jsonify
import pandas as pd
from datetime import datetime

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB

# Try imports for camelot; if not available fallback to pdfplumber
try:
    import camelot
    HAS_CAMELOT = True
except Exception:
    HAS_CAMELOT = False

import pdfplumber

def extract_with_camelot(pdf_path):
    tables = camelot.read_pdf(pdf_path, pages='all', flavor='lattice')
    if len(tables) == 0:
        tables = camelot.read_pdf(pdf_path, pages='all', flavor='stream')
    dfs = [t.df for t in tables]
    return dfs

def extract_with_pdfplumber(pdf_path):
    dfs = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            try:
                table = page.extract_table()
                if table:
                    df = pd.DataFrame(table[1:], columns=table[0])
                    dfs.append(df)
            except Exception:
                continue
    return dfs

@app.route('/convert', methods=['POST'])
def convert():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    f = request.files['file']
    if f.filename == '':
        return jsonify({'error': 'Empty filename'}), 400
    suffix = os.path.splitext(f.filename)[1].lower()
    if suffix != '.pdf':
        return jsonify({'error': 'Only PDF files supported'}), 400

    tmp_dir = tempfile.mkdtemp()
    pdf_path = os.path.join(tmp_dir, 'upload.pdf')
    f.save(pdf_path)

    try:
        dfs = []
        method = None
        if HAS_CAMELOT:
            try:
                dfs = extract_with_camelot(pdf_path)
                method = 'camelot'
            except Exception:
                dfs = []
        if not dfs:
            dfs = extract_with_pdfplumber(pdf_path)
            method = method or 'pdfplumber'

        if not dfs:
            return jsonify({'error': 'No tables detected'}), 422

        out_path = os.path.join(tmp_dir, f'output_{int(datetime.now().timestamp())}.xlsx')
        with pd.ExcelWriter(out_path, engine='openpyxl') as writer:
            for i, df in enumerate(dfs):
                sheet = f'Table_{i+1}'
                # sanitize sheet name length to avoid issues
                writer.book.create_sheet(sheet) if False else None
                df.to_excel(writer, sheet_name=sheet, index=False)
            # metadata sheet
            meta = pd.DataFrame([{
                'source_filename': f.filename,
                'extraction_method': method,
                'tables_extracted': len(dfs),
                'timestamp': datetime.utcnow().isoformat()
            }])
            meta.to_excel(writer, sheet_name='META', index=False)

        return send_file(out_path, as_attachment=True)
    finally:
        # cleanup temp dir after sending (best-effort)
        try:
            os.remove(pdf_path)
        except Exception:
            pass

@app.route('/ping', methods=['GET'])
def ping():
    return jsonify({'status':'ok'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
    
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))

