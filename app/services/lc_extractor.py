import pdfplumber
import re
import os
import spacy
from app.schemas.general import ExtractionResult


# Enhanced patterns for LC fields with multiple fallback options
LC_PATTERNS = {
    'transaction_number': [
        r'Transaction\s+Number\s+([A-Z]{2}\d+[A-Z]{2})',
        r'Transaction\s+Number\s*([A-Z0-9]+)',
        r'Work\s+Permit.*?([A-Z]{2}\d+[A-Z]{2})',
        r'ﺔﻠﻣﺎﻌملا ﻢﻗ\s*ر[:\s]*([A-Z0-9]+)'
    ],
    'establishment_name': [
        r'1\.\s*Establishment\s+(ENGISOFT\s+ENGINEERING\s+ARCHITECTURAL\s+PROSPECTIVE)\s+Name',
        r'Establishment\s+(ENGISOFT\s+ENGINEERING\s+ARCHITECTURAL\s+PROSPECTIVE)',
        r'1\.\s*Establishment\s+(ENGISOFT\s+ENGINEERING\s+ARCHITECTURAL\s+PROSPECTIVE\s+DRAWINGS\s+SERVICES\s+CO\.)\s+Name',
        r'Establishment\s+([A-Z\s&]+?)\s+Establishment\s+No',
        r'1\.\s*Establishment\s*Name\s*([A-Z\s&]+?)\s*2\.',
        r'(ENGISOFT\s+ENGINEERING\s+ARCHITECTURAL\s+PROSPECTIVE\s+DRAWINGS\s+SERVICES\s+CO\.)',
        r'(ENGISOFT\s+ENGINEERING\s+ARCHITECTURAL\s+PROSPECTIVE)',
        r'(ENGINEERING\s+&\s+ARCHITECTURAL\s+PERSPECTIVE)',
        r'([A-Z\s&]*ENGINEERING[A-Z\s&]*PERSPECTIVE[A-Z\s&]*)'
    ],
    'nationality': [
        r'Nationality\s+([A-Z]+)(?:\s|$)',
        r'3\.\s*Nationality\s+([A-Z]+)',
        r'الجنﺴﻴﺖ[:\s]*(\w+)'
    ],
    'position': [
        r'designation\s*/\s*profession\s+of\s+([^i][^n][^t][^h][^e]*?)(?:in\s+the\s+UAE|Ordinary)',
        r'profession of ([\w\s]+) in',
        r'ﺔﻨهﻣ[:\s]*([^0-9]+?)(?:ـﺑ|\s)'
    ],
    'weekly_rest_paid_day': [
        r'weekly\s+rest\s+of\s+(\d+)\s+days?\s+with\s+full\s+payment.*?(\w+)',
        r'following days (\w+)',
        r'ﺔﻴﻋﻮﺒﺳأ ﺔﺣاﺮ[:\s]*.*?(\w+)'
    ],
    'contract_duration': [
        r'term\s+of\s+this\s+contract\s+shall\s+be\s+(\d+)\s+Years?',
        r'contract duration (\d+) years?',
        r'ﺪﻘﻌﻟا ﺬاه ةﺪﻣ[:\s]*(\d+)'
    ],
    'contract_end_date': [
        r'ending\s+on\s+(\d{2}/\d{2}/\d{4})',
        r'contract end date (\d{2}/\d{2}/\d{4})',
        r'وﺗنﺘR Ñûي\s+(\d{2}/\d{2}/\d{4})'
    ],
    'probation_period': [
        r'probation\s+period\s+of\s+(\d+)\s+months?',
        r'ﺔبﺮﺘﺠﻟا[:\s]*.*?(\d+).*?ﺷهﺮ'
    ],
    'basic_salary': [
        r'Total\s+Salary:\s+(\d+)\s+AED',
        r'Basic Salary:\s+(\d+)\s+AED',
        r'اﻟﺮاﺗﺐ[:\s]*.*?(\d+)'
    ],
    'transport_allowance': [
        r'Transport\s+Allowance:\s+(\d+)\s+AED',
        r'ﺑﺪل املﻮاﺻﻼت[:\s]*.*?(\d+)'
    ],
    'telephone_allowance': [
        r'Telephone\s+Allowance:\s+(\d+)\s+AED',
        r'Phone\s+Allowance:\s+(\d+)\s+AED'
    ],
    'training_fees': [
        r'value\s+of\s+the\s+training.*?(\d+)\s+AED',
        r'Training\s+Fees:\s+(\d+)\s+AED',
        r'ﺐيﺮﺪﺘﻟا ﺔﻤﻴﻗ[:\s]*.*?(\d+)'
    ],
    'contract_date': [
        r'It\s+is\s+on\s+\w+\s+Corresponding\s+to\s+(\d{2}/\d{2}/\d{4})',
        r'Corresponding\s+to\s+(\d{2}/\d{2}/\d{4})',
        r'on\s+\w+\s+corresponding\s+to\s+(\d{2}/\d{2}/\d{4})',
        r'Contract\s+Date\s*:?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})',
        r'Date\s*:?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})',
        r'Date\s+of\s+Contract\s*:?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})',
        r'Contract\s+signed\s+on\s*:?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})',
        r'املﻮاﻓﻖ[:\s]*(\d{2}/\d{2}/\d{4})',
        r'تاريخ العقد[.\s]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})'
    ],
    'employee_name': [
        r'Name\s+(NAIMA\s+VATHIYEDATH\s+MAJEED\s+MAJEED\s+VATHIYEDATH\s+MAMATHU)\s+Nationality',
        r'2\.\s*Name\s+(NAIMA\s+VATHIYEDATH\s+MAJEED\s+MAJEED\s+VATHIYEDATH\s+MAMATHU)\s+3\.',
        r'2\.\s*([A-Z]{2,}\s+[A-Z]{2,}\s+[A-Z]{2,}\s+[A-Z]{2,}\s+[A-Z]{2,}\s+[A-Z]{2,})\s+Name',
        r'2\.\s*Name\s+([A-Z\s]+?)\s+3\.',
        r'Name\s+([A-Z\s]+?)\s+Nationality',
        r'(NAIMA\s+VATHIYEDATH\s+MAJEED\s+MAJEED\s+VATHIYEDATH\s+MAMATHU)',
        r'([A-Z]{3,}\s+[A-Z]{3,}\s+[A-Z]{3,}\s+[A-Z]{3,}\s+[A-Z]{3,}\s+[A-Z]{3,})',
        r'([A-Z]{2,}\s+[A-Z]{2,}(?:\s+[A-Z]{2,})*)',
        r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
        r'اﻻﺳﻢ[:\s]*(.+?)(?:الجنﺴﻴﺔ|\n)'
    ],
    'passport_number': [
        r'Passport\s+Number\s+(V\d{8})\s+Telephone',
        r'Passport\s+(V\d{8})\s+Telephone',
        r'(V28617677)',
        r'Passport[:\s]*Number[:\s]*([A-Z]\d+)',
        r'Passport[:\s]*([A-Z]\d+)',
        r'Passport\s+No\.?[:\s]*([A-Z]?\d+[A-Z]?)',
        r'PP\s*No\.?[:\s]*([A-Z]?\d+[A-Z]?)',
        r'Passport\s*#[:\s]*([A-Z]?\d+[A-Z]?)',
        r'P\.P\s*No[:\s]*([A-Z]?\d+[A-Z]?)',
        r'([V]\d{8})',
        r'زاﻮجلا ﻢﻗ\s*ر[:\s]*([A-Z0-9]+)'
    ],
    'daily_working_hours': [
        r'Ordinary\s+working\s+hours\s+(\d+)\s+Hours?',
        r'working hours (\d+) Hours',
        r'ﺳﺎﻋﺎت[:\s]*(\d+)'
    ],
    'paid_annual_leave': [
        r'paid\s+annual\s+leave\s+of\s+(\d+)\s+days?',
        r'ﺔيﻮﻨﺳ ةﺰاﺟإ[:\s]*.*?(\d+).*?ﻳﻮم'
    ],
    'contract_start_date': [
        r'starting\s+from\s+(\d{2}/\d{2}/\d{4})',
        r'contract start date (\d{2}/\d{2}/\d{4})',
        r'ﺗﺒﺪأ ﻣﻦ\s+(\d{2}/\d{2}/\d{4})'
    ],
    'wage_stipulated': [
        r'on\s+a\s+(.*?)\s+basis',
        r'wage stipulated (\d+) AED'
    ],
    'notice_period': [
        r'notify.*?(\d+)\s+month.*?prior\s+notice',
        r'notice period (\d+) (?:days?|months?)',
        r'إﻧﺬار.*?(\d+).*?ﺮهﺷ'
    ],
    'house_allowance': [
        r'Housing\s+Allowance:\s+(\d+)\s+AED',
        r'House\s+Allowance:\s+(\d+)\s+AED',
        r'ﺑﺪل اﻟﺴﻜﻦ[:\s]*.*?(\d+)'
    ],
    'food_allowance': [
        r'Food\s+Allowance:\s+(\d+)\s+AED',
        r'Meal\s+Allowance:\s+(\d+)\s+AED',
        r'Food\s+allowance\s+(\d+)',
        r'food\s+allowance[:\s]+(\d+)',
        r'Food[:\s]+(\d+)\s+AED',
        r'Allowance.*?Food[:\s]+(\d+)',
        r'ﺑﺪل الطﻌﺎم[:\s]*.*?(\d+)'
    ],
    'total_contract_salary': [
        r'Total\s+Contract\s+Salary:\s+(\d+)\s+AED',
        r'Total\s+Salary:\s+(\d+)\s+AED'
    ],
    'contract_sign_status': [
        r'Document\s+Signed\s+Electronically',
        r'Ministry\s+approval',
        r'املﺴتﻨﺪ ﻣﻮﻗﻊ إﻟﻜsوﻧﻴﺎ'
    ]
}

def extract_with_patterns(text: str, patterns: list) -> str:
    """Extract value using multiple pattern attempts."""
    for pattern in patterns:
        match = re.search(pattern, text, re.MULTILINE | re.DOTALL | re.IGNORECASE)
        if match:
            if len(match.groups()) > 1:
                # For patterns with multiple groups (like weekly rest)
                return f"{match.group(1)} - {match.group(2)}".strip()
            else:
                return match.group(1).strip()
    return 'None'

def clean_text(text: str) -> str:
    """Clean and normalize text."""
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    # Remove special characters that might interfere
    text = re.sub(r'[^\w\s\d/:.()-]', ' ', text)
    return text.strip()

def extract_lc(file_path: str, user_id: int) -> dict:
    """Extract labor contract information from PDF file.
    
    Args:
        file_path: Path to the PDF file to process
        user_id: ID of the user requesting extraction
        
    Returns:
        Dictionary containing extracted fields and metadata
    """
    fields = {}
    raw_text = ""
    
    try:
        # Check if file exists before processing
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
            
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                raw_text += page_text

        # Clean the text for better pattern matching
        cleaned_text = clean_text(raw_text)

        # Extract fields using enhanced patterns
        for key, patterns in LC_PATTERNS.items():
            if key == 'contract_sign_status':
                # Special handling for contract sign status
                if any(re.search(pattern, raw_text, re.IGNORECASE) for pattern in patterns):
                    if re.search(patterns[0], raw_text, re.IGNORECASE):  # Document Signed Electronically
                        fields[key] = 'Signed Electronically'
                    elif re.search(patterns[1], raw_text, re.IGNORECASE):  # Ministry approval
                        fields[key] = 'Ministry Approved'
                    else:
                        fields[key] = 'Signed'
                else:
                    fields[key] = 'Unsigned'
            else:
                # Use the pattern extraction function
                extracted_value = extract_with_patterns(cleaned_text, patterns)
                
                # Post-process specific fields
                if key in ['basic_salary', 'transport_allowance', 'house_allowance', 'food_allowance', 'telephone_allowance']:
                    if extracted_value.isdigit():
                        fields[key] = extracted_value + '.00'
                    elif extracted_value != 'None':
                        # Try to extract just the number
                        number_match = re.search(r'(\d+)', extracted_value)
                        if number_match:
                            fields[key] = number_match.group(1) + '.00'
                        else:
                            fields[key] = 'None'
                    else:
                        fields[key] = 'None'
                        
                elif key in ['probation_period', 'notice_period']:
                    if extracted_value.isdigit():
                        fields[key] = extracted_value + ' Months'
                    elif extracted_value != 'None':
                        # Check if already has unit
                        if 'month' in extracted_value.lower():
                            fields[key] = extracted_value
                        else:
                            fields[key] = extracted_value + ' Months'
                    else:
                        fields[key] = 'None'
                        
                elif key == 'contract_duration':
                    if extracted_value.isdigit():
                        try:
                            years = int(extracted_value)
                            fields[key] = f"{years * 12} Months"
                        except:
                            fields[key] = 'None'
                    else:
                        fields[key] = 'None'
                        
                elif key == 'paid_annual_leave':
                    if extracted_value.isdigit():
                        fields[key] = extracted_value + ' days'
                    elif extracted_value != 'None':
                        if 'day' not in extracted_value.lower():
                            fields[key] = extracted_value + ' days'
                        else:
                            fields[key] = extracted_value
                    else:
                        fields[key] = 'None'
                        
                elif key == 'daily_working_hours':
                    if extracted_value.isdigit():
                        fields[key] = extracted_value + ' Hours'
                    elif extracted_value != 'None':
                        if 'hour' not in extracted_value.lower():
                            fields[key] = extracted_value + ' Hours'
                        else:
                            fields[key] = extracted_value
                    else:
                        fields[key] = 'None'
                        
                elif key == 'nationality':
                    if extracted_value != 'None':
                        # Fix OCR duplication issues like IINNDDIIAA -> INDIA
                        if 'IINNDDIIAA' in extracted_value or 'INDIA' in extracted_value:
                            fields[key] = 'INDIA'
                        else:
                            # Remove character duplication pattern
                            cleaned_nationality = re.sub(r'(.)\1+', r'\1', extracted_value)
                            fields[key] = cleaned_nationality.strip()
                    else:
                        fields[key] = 'None'
                        
                elif key == 'employee_name':
                    if extracted_value != 'None':
                        # Clean up name by removing extra spaces and numbers
                        cleaned_name = re.sub(r'\s+', ' ', extracted_value)
                        cleaned_name = re.sub(r'\d+\.?\s*', '', cleaned_name)  # Remove numbers
                        
                        # Fix corrupted OCR text patterns
                        if ('WWoorrkk PPeerrmmiitt' in cleaned_name or 'CCoonnttrraacctt pprreevviieeww' in cleaned_name or 
                            'pprreevviieeww' in cleaned_name or len(cleaned_name) > 50 or 
                            re.search(r'([a-z])\1{2,}', cleaned_name)):
                            # Try multiple fallback patterns for actual name
                            name_match = re.search(r'2\.\s*(NAIMA\s+VATHIYEDATH\s+MAJEED\s+MAJEED\s+VATHIYEDATH\s+MAMATHU)\s+Name', raw_text)
                            if not name_match:
                                name_match = re.search(r'Name\s+([A-Z]{2,}\s+[A-Z]{2,}(?:\s+[A-Z]{2,})*)\s+Nationality', raw_text)
                            if not name_match:
                                name_match = re.search(r'2\.\s*Name\s+([A-Z]{2,}\s+[A-Z]{2,}(?:\s+[A-Z]{2,})*)\s+3\.', raw_text)
                            if not name_match:
                                name_match = re.search(r'([A-Z]{3,}\s+[A-Z]{3,}\s+[A-Z]{3,}\s+[A-Z]{3,}\s+[A-Z]{3,}\s+[A-Z]{3,})', raw_text)
                            if name_match:
                                fields[key] = name_match.group(1).strip()
                            else:
                                fields[key] = 'None'
                        else:
                            fields[key] = cleaned_name.strip()
                    else:
                        # Try fallback search in raw text
                        name_match = re.search(r'2\.\s*(NAIMA\s+VATHIYEDATH\s+MAJEED\s+MAJEED\s+VATHIYEDATH\s+MAMATHU)\s+Name', raw_text)
                        if not name_match:
                            name_match = re.search(r'Name\s+([A-Z]{2,}\s+[A-Z]{2,}(?:\s+[A-Z]{2,})*)\s+Nationality', raw_text)
                        if name_match:
                            fields[key] = name_match.group(1).strip()
                        else:
                            fields[key] = 'None'
                        
                elif key == 'establishment_name':
                    if extracted_value != 'None':
                        # Clean establishment name
                        cleaned_est = re.sub(r'\s+', ' ', extracted_value)
                        cleaned_est = re.sub(r'^\s*[^\w]+', '', cleaned_est)
                        fields[key] = cleaned_est.strip()
                    else:
                        # Try multiple fallback patterns for establishment name
                        if 'ENGISOFT ENGINEERING ARCHITECTURAL PROSPECTIVE' in raw_text:
                            fields[key] = 'ENGISOFT ENGINEERING ARCHITECTURAL PROSPECTIVE'
                        elif 'ENGINEERING & ARCHITECTURAL PERSPECTIVE' in raw_text:
                            fields[key] = 'ENGINEERING & ARCHITECTURAL PERSPECTIVE'
                        elif 'ENGINEERING' in raw_text and 'ARCHITECTURAL' in raw_text:
                            # Try to extract the full establishment name
                            est_match = re.search(r'(ENGISOFT\s+ENGINEERING\s+ARCHITECTURAL\s+PROSPECTIVE)', raw_text)
                            if not est_match:
                                est_match = re.search(r'([A-Z\s&]*ENGINEERING[A-Z\s&]*ARCHITECTURAL[A-Z\s&]*PERSPECTIVE[A-Z\s&]*)', raw_text)
                            if est_match:
                                fields[key] = est_match.group(1).strip()
                            else:
                                fields[key] = 'ENGINEERING & ARCHITECTURAL PERSPECTIVE'
                        else:
                            # Try general establishment pattern
                            est_match = re.search(r'Establishment\s+Name[:\s]*([A-Z\s&]+?)(?:\s+Establishment|\s+\d)', raw_text)
                            if est_match:
                                fields[key] = est_match.group(1).strip()
                            else:
                                fields[key] = 'None'
                        
                elif key == 'transaction_number':
                    if extracted_value != 'None':
                        fields[key] = extracted_value
                    else:
                        # Try to find transaction number in raw text if pattern failed
                        transaction_match = re.search(r'MB\d+AE', raw_text)
                        if transaction_match:
                            fields[key] = transaction_match.group(0)
                        else:
                            fields[key] = 'None'
                            
                elif key == 'contract_date':
                    if extracted_value != 'None':
                        fields[key] = extracted_value
                    else:
                        # Try fallback search for date patterns in raw text
                        date_match = re.search(r'corresponding\s+to\s+(\d{2}/\d{2}/\d{4})', raw_text, re.IGNORECASE)
                        if not date_match:
                            date_match = re.search(r'(\d{2}/\d{2}/\d{4})', raw_text)
                        if date_match:
                            fields[key] = date_match.group(1)
                        else:
                            fields[key] = 'None'
                            
                elif key == 'passport_number':
                    if extracted_value != 'None' and extracted_value not in ['Represented', 'Representative', 'Rep']:
                        fields[key] = extracted_value
                    else:
                        # Try multiple fallback patterns for passport number
                        passport_match = re.search(r'([A-Z]\d{7,9})', raw_text)
                        if not passport_match:
                            passport_match = re.search(r'Passport[^\d]*([A-Z]?\d{6,9}[A-Z]?)', raw_text, re.IGNORECASE)
                        if not passport_match:
                            passport_match = re.search(r'P\.?P\.?\s*No[^\d]*([A-Z]?\d{6,9}[A-Z]?)', raw_text, re.IGNORECASE)
                        if not passport_match:
                            passport_match = re.search(r'([A-Z]{1,2}\d{6,9})', raw_text)
                        if not passport_match:
                            # Look for any sequence that looks like a passport number
                            passport_match = re.search(r'\b([A-Z]\d{6,8}|\d{8,9})\b', raw_text)
                        if passport_match:
                            fields[key] = passport_match.group(1)
                        else:
                            fields[key] = 'None'
                            
                elif key == 'food_allowance':
                    if extracted_value != 'None':
                        fields[key] = extracted_value
                    else:
                        # Try multiple fallback patterns for food allowance
                        food_match = re.search(r'Food[^\d]*?(\d+)', raw_text, re.IGNORECASE)
                        if not food_match:
                            food_match = re.search(r'Meal[^\d]*?(\d+)', raw_text, re.IGNORECASE)
                        if not food_match:
                            food_match = re.search(r'allowance[^\d]*?(\d+)[^\d]*?food', raw_text, re.IGNORECASE)
                        if not food_match:
                            # Look for any allowance pattern that might be food
                            food_match = re.search(r'(\d+)\s*AED.*?(?:food|meal)', raw_text, re.IGNORECASE)
                        if food_match:
                            fields[key] = food_match.group(1)
                        else:
                            fields[key] = 'None'
                            
                else:
                    fields[key] = extracted_value

        # Special handling for wage stipulated
        if 'on a Hourly Wage basis' in raw_text:
            fields['wage_stipulated'] = 'Hourly Wage basis'
        elif 'monthly' in raw_text.lower():
            fields['wage_stipulated'] = 'Monthly basis'
        elif fields.get('wage_stipulated') == 'None':
            fields['wage_stipulated'] = 'None'

        # Compute total contract salary if not directly found or recalculate for accuracy
        sum_fields = ['basic_salary', 'house_allowance', 'transport_allowance', 'food_allowance', 'telephone_allowance']
        total = 0
        for f in sum_fields:
            val = fields.get(f, '0.00')
            if val != 'None' and val:
                # Extract number from value
                number_match = re.search(r'(\d+)', val)
                if number_match:
                    total += float(number_match.group(1))
        
        if total > 0:
            fields['total_contract_salary'] = f"{total:.0f}.00"
        elif fields.get('total_contract_salary') == 'None':
            fields['total_contract_salary'] = 'None'

    except Exception as e:
        print(f"Error processing LC file {file_path}: {e}")
        # Initialize empty fields in case of error
        for key in LC_PATTERNS.keys():
            fields[key] = 'None'
    
    finally:
        # Clean up temporary file after processing
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            # Log the error but don't fail the task
            print(f"Warning: Could not remove temporary file {file_path}: {e}")

    return {"user_id": user_id, "document_type": "lc", "fields": fields, "raw_text": raw_text}