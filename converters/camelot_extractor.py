# helper (optional) - main logic in app.py for starter
try:
    import camelot
except Exception:
    camelot = None

def extract(pdf_path):
    if camelot is None:
        return []
    tables = camelot.read_pdf(pdf_path, pages='all', flavor='lattice')
    if len(tables) == 0:
        tables = camelot.read_pdf(pdf_path, pages='all', flavor='stream')
    return [t.df for t in tables]
