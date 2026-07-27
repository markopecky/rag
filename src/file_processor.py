"""
File processing utilities for documents and images.
Handles PDFs, DOCX, and image files (with OCR).
"""
import os
import logging
from pathlib import Path
from typing import Optional, List, Tuple
from io import BytesIO

try:
    from PIL import Image
    import pytesseract
    HAS_PYTESSERACT = True
except ImportError:
    HAS_PYTESSERACT = False

try:
    import PyPDF2
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

logger = logging.getLogger(__name__)


def extract_text_from_pdf(file_content: bytes) -> str:
    """Extract text from PDF using PyPDF2."""
    if not HAS_PYPDF2:
        logger.warning("PyPDF2 not installed. Install with: pip install PyPDF2")
        return ""
    
    try:
        pdf_file = BytesIO(file_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        text = ""
        
        for page_num in range(len(pdf_reader.pages)):
            page = pdf_reader.pages[page_num]
            text += page.extract_text()
            text += f"\n[Page {page_num + 1}]\n"
        
        return text.strip()
    except Exception as e:
        logger.error(f"Error extracting text from PDF: {e}")
        return ""


def extract_text_from_docx(file_content: bytes) -> str:
    """Extract text from DOCX files."""
    if not HAS_DOCX:
        logger.warning("python-docx not installed. Install with: pip install python-docx")
        return ""
    
    try:
        docx_file = BytesIO(file_content)
        doc = Document(docx_file)
        text = ""
        
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text += paragraph.text + "\n"
        
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        text += cell.text + " | "
                text += "\n"
        
        return text.strip()
    except Exception as e:
        logger.error(f"Error extracting text from DOCX: {e}")
        return ""


def extract_text_from_image(file_content: bytes) -> str:
    """Extract text from image using OCR (Tesseract)."""
    if not HAS_PYTESSERACT:
        logger.warning("pytesseract not installed. Install with: pip install pytesseract")
        return ""
    
    try:
        image = Image.open(BytesIO(file_content))
        
        # Try to extract text using Tesseract OCR
        try:
            text = pytesseract.image_to_string(image, lang='ces+eng')  # Czech + English
            return text.strip()
        except Exception as ocr_error:
            logger.warning(f"OCR processing failed: {ocr_error}. Returning image metadata.")
            # Return image metadata as fallback
            return f"[Image: {image.size[0]}x{image.size[1]}, Format: {image.format}]"
    
    except Exception as e:
        logger.error(f"Error processing image: {e}")
        return ""


def extract_text_from_txt(file_content: bytes) -> str:
    """Extract text from plain text files."""
    try:
        return file_content.decode('utf-8', errors='ignore').strip()
    except Exception as e:
        logger.error(f"Error reading text file: {e}")
        return ""


def process_uploaded_file(filename: str, file_content: bytes) -> Tuple[str, Optional[str]]:
    """
    Process an uploaded file and extract text content.
    
    Args:
        filename: Name of the uploaded file
        file_content: Binary content of the file
    
    Returns:
        Tuple of (extracted_text, error_message). If error_message is not None, extraction failed.
    """
    file_ext = Path(filename).suffix.lower()
    
    if file_ext == '.pdf':
        text = extract_text_from_pdf(file_content)
        if not text:
            return "", "Failed to extract text from PDF"
        return text, None
    
    elif file_ext in ['.docx', '.doc']:
        if file_ext == '.doc':
            return "", "DOC format not fully supported. Please convert to DOCX or PDF."
        text = extract_text_from_docx(file_content)
        if not text:
            return "", "Failed to extract text from DOCX"
        return text, None
    
    elif file_ext in ['.txt', '.md']:
        text = extract_text_from_txt(file_content)
        if not text:
            return "", "Failed to read text file"
        return text, None
    
    elif file_ext in ['.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff']:
        text = extract_text_from_image(file_content)
        if not text:
            return "", f"Failed to process image. Make sure pytesseract and Tesseract OCR are installed."
        return text, None
    
    else:
        return "", f"Unsupported file format: {file_ext}. Supported: PDF, DOCX, TXT, MD, JPG, PNG, BMP, GIF, TIFF"


def validate_file(filename: str, file_size: int, max_size_mb: int = 50) -> Optional[str]:
    """
    Validate uploaded file.
    
    Args:
        filename: Name of the file
        file_size: Size of the file in bytes
        max_size_mb: Maximum allowed file size in MB
    
    Returns:
        Error message if validation fails, None otherwise
    """
    if file_size == 0:
        return "File is empty"
    
    if file_size > max_size_mb * 1024 * 1024:
        return f"File too large. Maximum size: {max_size_mb}MB"
    
    file_ext = Path(filename).suffix.lower()
    allowed_extensions = ['.pdf', '.docx', '.doc', '.txt', '.md', 
                         '.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff']
    
    if file_ext not in allowed_extensions:
        return f"File type not supported. Allowed: {', '.join(allowed_extensions)}"
    
    return None
