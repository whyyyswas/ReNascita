import pytesseract
from pdf2image import convert_from_path
import cv2
import os
import tempfile
from PIL import Image
import re
pytesseract.pytesseract.tesseract_cmd = r"C:\Users\dipta\OneDrive\Desktop\combine\final\Tesseract-OCR\Tesseract-OCR\tesseract.exe"
POPPLER_PATH = r"C:\Users\dipta\OneDrive\Desktop\combine\final\Release-24.08.0-0\poppler-24.08.0\Library\bin"

def convert_pdf_to_images(pdf_path, dpi=300):
    images = convert_from_path(pdf_path, dpi=dpi, poppler_path=POPPLER_PATH)
    image_paths = []
    for i, img in enumerate(images):
        path = os.path.join(tempfile.gettempdir(), f"page_{i+1}.png")
        img.save(path, 'PNG')
        image_paths.append(path)
    return image_paths

def ocr_image(image_path):
    img = cv2.imread(image_path)
    data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
    results = []
    for i in range(len(data['text'])):
        if int(data['conf'][i]) > 40 and data['text'][i].strip() != '':
            word_info = {
                "text": data['text'][i],
                "left": data['left'][i],
                "top": data['top'][i],
                "width": data['width'][i],
                "height": data['height'][i],
                "conf": float(data['conf'][i])
            }
            results.append(word_info)
    return results

def extract_fields_from_boxes(boxes):
    full_text = ' '.join([b['text'] for b in boxes])
    invoice_number = None
    invoice_patterns = [
        r"Invoice\s+Summary\s+([0-9]{6,})",                      
        r"(INV[-/]?\d{4}[-/]?\d{2}[-/]?\d+)",                    
        r"Order ID[:\s]*([A-Z0-9]+)",                            
        r"#\s*([a-z0-9_\-]+)",                                   
        r"Invoice\s*Number\s*[:\s]\s*([A-Z0-9\s]+)"             
    ]

    for pat in invoice_patterns:
        match = re.search(pat, full_text, re.IGNORECASE)
        if match:
            invoice_number = match.group(1).strip()
            break

    date = None
    clean_text = full_text.replace(",", "").replace("\n", " ").lower()
    date_patterns = [
        r"(?:invoice\s+date|date)[:\s]*(\w+\s+\d{1,2}\s+\d{4})",
        r"total amount due on\s+(\w+\s+\d{1,2}\s+\d{4})",
        r"(\b\d{1,2}[/-]\d{1,2}[/-]\d{4}\b)"
    ]
    for pat in date_patterns:
        match = re.search(pat, clean_text, re.IGNORECASE)
        if match:
            date = match.group(1).title()
            break

    amount = None
    match = re.search(r"TOTAL\s+AMOUNT\s+DUE[^$]*\$?\s*([0-9]+\.[0-9]{2})", full_text, re.IGNORECASE)
    if match:
        amount = match.group(1)
    if not amount:
        match = re.search(r"\bTotal\b[^$=\n]*\$[\s]*([0-9]+\.[0-9]{2})", full_text, re.IGNORECASE)
        if match:
            amount = match.group(1)
    if not amount:
        match = re.search(r"Grand\s+Total\s*[:=]?\s*([0-9]+\.[0-9]{2})", full_text, re.IGNORECASE)
        if match:
            amount = match.group(1)
    if not amount:
        match = re.search(r"\bTotal[:\s]*\$?\s*([0-9]+\.[0-9]{2})", full_text, re.IGNORECASE)
        if match:
            amount = match.group(1)
    if not amount:
        all_amounts = re.findall(r"[\$₹]?\s*([0-9]+\.[0-9]{2})", full_text)
        if all_amounts:
            amount = all_amounts[-1]

    vendor = "Unknown"
    known_vendors = [
        "amazon web services", "azure interior",
        "flipkart", "ws retail services"
    ]
    for name in known_vendors:
        if name in full_text.lower():
            vendor = name.title()
            break
    if vendor == "Unknown":
        match = re.search(r"^([A-Z][a-z]+\s+[A-Z][a-z]+)\s+[a-zA-Z0-9._%+-]+@[a-z0-9.-]+", full_text, re.IGNORECASE)
        if match:
            vendor = match.group(1)

    return {
        "Invoice Number": invoice_number,
        "Date": date,
        "Amount": amount,
        "Vendor": vendor
    }

def extract_invoice_data(pdf_path):
    images = convert_pdf_to_images(pdf_path)
    structured_data = {
        "Invoice Number": None,
        "Date": None,
        "Amount": None,
        "Vendor": None
    }
    for image in images:
        boxes = ocr_image(image)
        fields = extract_fields_from_boxes(boxes)
        for key in structured_data:
            if not structured_data[key] and fields[key]:
                structured_data[key] = fields[key]
    return structured_data
