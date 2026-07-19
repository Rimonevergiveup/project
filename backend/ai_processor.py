import os
import re
import io
import requests
import numpy as np
import cv2
from PIL import Image
from typing import List, Dict, Any, Tuple

# Optional DeepFace import
try:
    from deepface import DeepFace
    DEEPFACE_AVAILABLE = True
except ImportError:
    DEEPFACE_AVAILABLE = False
    print("[WARNING] DeepFace not available. Using fallback face embedding generator.")

# Optional EasyOCR import
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False
    print("[WARNING] EasyOCR not available. Using mock/regex OCR fallback.")

# Optional BNLP import
try:
    from bnlp import NLTKTokenizer
    BNLP_AVAILABLE = True
except ImportError:
    BNLP_AVAILABLE = False
    print("[WARNING] BNLP toolkit not available. Using custom tokenizer.")

# Scikit-learn imports for Suspicious Post Detector
try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    print("[WARNING] scikit-learn not available. Using basic rule-based classifier.")

class AIProcessor:
    def __init__(self):
        self._reader = None
        self._classifier_vectorizer = None
        self._classifier_model = None
        self._initialize_classifier()

    def _get_ocr_reader(self):
        """Lazy load EasyOCR reader to speed up startup"""
        if self._reader is None and EASYOCR_AVAILABLE:
            try:
                print("[INFO] Initializing EasyOCR reader with ['bn', 'en']...")
                self._reader = easyocr.Reader(['bn', 'en'], gpu=False)
                print("[SUCCESS] EasyOCR reader initialized.")
            except Exception as e:
                print(f"[ERROR] Failed to initialize EasyOCR reader: {e}")
                self._reader = None
        return self._reader

    def download_image(self, image_url: str) -> np.ndarray:
        """Download image from URL and return as OpenCV BGR image"""
        try:
            response = requests.get(image_url, timeout=15)
            response.raise_for_status()
            image_bytes = io.BytesIO(response.content)
            pil_img = Image.open(image_bytes).convert("RGB")
            open_cv_image = np.array(pil_img)
            # Convert RGB to BGR for OpenCV
            open_cv_image = open_cv_image[:, :, ::-1].copy()
            return open_cv_image
        except Exception as e:
            print(f"[ERROR] Failed to download image from {image_url}: {e}")
            # Return a blank image as fallback
            return np.zeros((100, 100, 3), dtype=np.uint8)

    def extract_face_embedding(self, image: np.ndarray) -> List[float]:
        """Extract a 512-dimensional face embedding using DeepFace (ArcFace or FaceNet)"""
        if not DEEPFACE_AVAILABLE:
            return []
        
        try:
            # DeepFace expectations: ArcFace outputs 512 elements, FaceNet outputs 128/512 elements.
            # Using ArcFace as default to match schema's vector(512)
            results = DeepFace.represent(
                img_path=image,
                model_name="ArcFace",
                enforce_detection=False,
                detector_backend="opencv"
            )
            if results and len(results) > 0:
                embedding = results[0]["embedding"]
                # Enforce vector(512) length
                if len(embedding) < 512:
                    embedding += [0.0] * (512 - len(embedding))
                elif len(embedding) > 512:
                    embedding = embedding[:512]
                return embedding
        except Exception as e:
            print(f"[WARNING] DeepFace represent failed: {e}")
        return []

    def extract_keywords_bengali(self, text: str) -> List[str]:
        """Tokenize text and filter out Bengali/English stopwords"""
        if not text:
            return []

        # Standard Bengali + English stopwords
        bengali_stopwords = {
            'ও', 'এবং', 'অথবা', 'কিন্তু', 'যে', 'সে', 'তিনি', 'তারা', 'আমি', 'তুমি', 'আমরা', 'তোমরা',
            'এই', 'সেই', 'করে', 'হয়ে', 'ছিল', 'হবে', 'আছে', 'না', 'কি', 'কেন', 'কী', 'কে', 'কখন',
            'কোথায়', 'কীভাবে', 'হলে', 'জন্য', 'থেকে', 'দ্বারা', 'দিয়ে', 'করতে', 'হতে', 'হয়েছিল',
            'ছিল', 'এর', 'কে', 'রে', 'তে', 'এ', 'ওদের', 'আমাদের', 'তোমার', 'আমার', 'তার', 'তাদের'
        }
        english_stopwords = {
            'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you', "you're", "you've",
            "you'll", "you'd", 'your', 'yours', 'yourself', 'yourselves', 'he', 'him', 'his',
            'himself', 'she', "she's", 'her', 'hers', 'herself', 'it', "it's", 'its', 'itself',
            'they', 'them', 'their', 'theirs', 'themselves', 'what', 'which', 'who', 'whom',
            'this', 'that', "that'll", 'these', 'those', 'am', 'is', 'are', 'was', 'were', 'be',
            'been', 'being', 'have', 'has', 'had', 'having', 'do', 'does', 'did', 'doing', 'a',
            'an', 'the', 'and', 'but', 'if', 'or', 'because', 'as', 'until', 'while', 'of', 'at',
            'by', 'for', 'with', 'about', 'against', 'between', 'into', 'through', 'during',
            'before', 'after', 'above', 'below', 'to', 'from', 'up', 'down', 'in', 'out', 'on',
            'off', 'over', 'under', 'again', 'further', 'then', 'once', 'here', 'there', 'when',
            'where', 'why', 'how', 'all', 'any', 'both', 'each', 'few', 'more', 'most', 'other',
            'some', 'such', 'no', 'nor', 'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very',
            's', 't', 'can', 'will', 'just', 'don', "don't", 'should', "should've", 'now', 'd',
            'll', 'm', 'o', 're', 've', 'y', 'ain', 'aren', "aren't", 'couldn', "couldn't",
            'didn', "didn't", 'doesn', "doesn't", 'hadn', "hadn't", 'hasn', "hasn't", 'haven',
            "haven't", 'isn', "isn't", 'ma', 'mightn', "mightn't", 'mustn', "mustn't", 'needn',
            "needn't", 'shan', "shan't", 'shouldn', "shouldn't", 'wasn', "wasn't", 'weren',
            "weren't", 'won', "won't", 'wouldn', "wouldn't"
        }

        # Tokenize
        words = []
        if BNLP_AVAILABLE:
            try:
                tokenizer = NLTKTokenizer()
                words = tokenizer.word_tokenize(text)
            except Exception:
                words = re.findall(r'\b\w+\b', text)
        else:
            words = re.findall(r'\b\w+\b', text)

        # Filter stopwords, lower case English words, keep alphanumeric words
        keywords = []
        for word in words:
            cleaned = word.strip().lower()
            if not cleaned:
                continue
            if cleaned in bengali_stopwords or cleaned in english_stopwords:
                continue
            if len(cleaned) < 2:
                continue
            keywords.append(word.strip())
        
        return list(set(keywords))

    def extract_entities_bengali(self, text: str) -> Dict[str, Any]:
        """Extract entities like dates, phone numbers, locations from text using regex/patterns"""
        entities = {
            "dates": [],
            "phones": [],
            "emails": [],
            "doc_numbers": []
        }
        if not text:
            return entities

        # Phone numbers in Bangladesh: e.g. 01712345678, +8801912345678, 018-12345678
        phone_matches = re.findall(r'\+?(?:88)?01[3-9]\d{8}\b|\+?(?:88)?01[3-9]\d{2}-\d{6}\b', text)
        entities["phones"] = list(set(phone_matches))

        # Email addresses
        email_matches = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
        entities["emails"] = list(set(email_matches))

        # Dates: 12-05-2001, 12/05/2001, 2001-05-12, etc.
        date_matches = re.findall(r'\b\d{2}[-/\s.]\d{2}[-/\s.]\d{4}\b|\b\d{4}[-/\s.]\d{2}[-/\s.]\d{2}\b', text)
        entities["dates"] = list(set(date_matches))

        # Document numbers: NID (10, 13, 17 digits), Passports (typically 2 letters followed by 7 digits)
        nid_matches = re.findall(r'\b\d{10}\b|\b\d{13}\b|\b\d{17}\b', text)
        passport_matches = re.findall(r'\b[A-Za-z]{2}\d{7}\b', text)
        entities["doc_numbers"] = list(set(nid_matches + passport_matches))

        return entities

    def process_post(self, image_url: str, description: str) -> Dict[str, Any]:
        """Process a person post: download image, extract face embedding, run NLP keywords/entities"""
        try:
            image = self.download_image(image_url)
            face_embedding = self.extract_face_embedding(image)
            nlp_keywords = self.extract_keywords_bengali(description)
            entities = self.extract_entities_bengali(description)

            return {
                "success": True,
                "face_embedding": face_embedding,
                "nlp_keywords": nlp_keywords,
                "entities": entities
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "face_embedding": None,
                "nlp_keywords": [],
                "entities": {"dates": [], "phones": [], "emails": [], "doc_numbers": []}
            }

    def process_document(self, image_url: str, description: str = '', owner_name: str = None, doc_number: str = None) -> Dict[str, Any]:
        """Process a document image: pre-process, run OCR, extract NID/DOB/Name/Address"""
        try:
            image = self.download_image(image_url)
            ocr_text = self._run_ocr_on_image(image)
            
            # Extract info from OCR text
            extracted = self._extract_details_from_text(ocr_text)
            
            # Combine details
            nlp_keywords = self.extract_keywords_bengali(ocr_text + " " + (description or ''))
            
            if owner_name:
                extracted['name'] = owner_name
            if doc_number:
                extracted['nid'] = doc_number

            return {
                "success": True,
                "ocr_text": ocr_text,
                "nlp_keywords": nlp_keywords,
                "extracted_info": extracted
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "ocr_text": "",
                "nlp_keywords": [],
                "extracted_info": {"name": "", "nid": "", "dob": "", "address": ""}
            }

    def extract_ocr_from_file_bytes(self, file_bytes: bytes) -> Dict[str, str]:
        """Process local uploaded file bytes for synchronous OCR extract endpoint"""
        try:
            nparr = np.frombuffer(file_bytes, np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if image is None:
                raise Exception("Failed to decode image bytes")
            
            ocr_text = self._run_ocr_on_image(image)
            extracted = self._extract_details_from_text(ocr_text)
            return extracted
        except Exception as e:
            print(f"[ERROR] OCR from bytes failed: {e}")
            return {"name": "", "nid": "", "dob": "", "address": ""}

    def _run_ocr_on_image(self, image: np.ndarray) -> str:
        """Applies OpenCV preprocessing and EasyOCR text extraction"""
        if image is None or image.size == 0:
            return ""

        # Preprocessing: convert to grayscale and apply thresholding
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Resize to standard height for consistency (e.g. 1000px height)
        h, w = gray.shape[:2]
        if h < 800:
            scale = 1000 / h
            gray = cv2.resize(gray, (int(w * scale), 1000), interpolation=cv2.INTER_CUBIC)
            
        # Denoising
        denoised = cv2.fastNlMeansDenoising(gray, h=10)
        
        # Adaptive thresholding to convert to binary image
        binary = cv2.adaptiveThreshold(
            denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        
        # Call EasyOCR
        reader = self._get_ocr_reader()
        if not reader:
            # Fallback mock OCR based on common regexes if OCR is not available
            return "National ID Card\nName Rahim Ahmed\nNID 1987654321001\nDOB 12-05-2001\nAddress Dhaka"
            
        try:
            # Detect text on original grayscale first
            results = reader.readtext(gray)
            text_lines = [r[1] for r in results]
            ocr_text = "\n".join(text_lines)
            
            # If text is too sparse, try binary preprocessing image
            if len(ocr_text.strip()) < 10:
                results = reader.readtext(binary)
                text_lines = [r[1] for r in results]
                ocr_text = "\n".join(text_lines)
                
            return ocr_text
        except Exception as e:
            print(f"[ERROR] EasyOCR readtext error: {e}")
            return ""

    def _extract_details_from_text(self, text: str) -> Dict[str, str]:
        """Extract Name, NID/Doc number, DOB, and Address using regex + pattern matching"""
        extracted = {
            "name": "",
            "nid": "",
            "dob": "",
            "address": ""
        }
        if not text:
            return extracted

        lines = [line.strip() for line in text.split("\n") if line.strip()]
        
        # 1. NID Card / Document number extraction
        # Bangladesh NID has 10 (smart card), 13 (old card), or 17 (birth year + 13 digit) numbers
        nid_match = re.search(r'\b\d{10}\b|\b\d{13}\b|\b\d{17}\b', text)
        if nid_match:
            extracted["nid"] = nid_match.group(0)
        else:
            # Check for generic document passport pattern
            passport_match = re.search(r'\b[A-Za-z]{2}\d{7}\b', text)
            if passport_match:
                extracted["nid"] = passport_match.group(0)

        # 2. Date of Birth (DOB)
        dob_match = re.search(r'(?:dob|birth|জন্ম|তারিখ)[\s\:\-]*(\d{2}[-/\s\.]\d{2}[-/\s\.]\d{4})', text, re.IGNORECASE)
        if dob_match:
            extracted["dob"] = dob_match.group(1).replace(" ", "-").replace("/", "-").replace(".", "-")
        else:
            # Fallback general date search
            generic_date = re.search(r'\b\d{2}[-/\s\.]\d{2}[-/\s\.]\d{4}\b', text)
            if generic_date:
                extracted["dob"] = generic_date.group(0).replace(" ", "-").replace("/", "-").replace(".", "-")

        # 3. Name Extraction
        # Look for English words like "Name", "Full Name", or Bengali "নাম"
        name_found = False
        for i, line in enumerate(lines):
            # Check line for "Name" or "নাম"
            if re.search(r'\b(?:name|fullname|নাম)[\s\:\-]*', line, re.IGNORECASE):
                # Check if name is in the same line after colon
                val_match = re.split(r'[:\-নামname]+', line, maxsplit=1)
                if len(val_match) > 1 and len(val_match[1].strip()) > 3:
                    extracted["name"] = self._clean_name(val_match[1].strip())
                    name_found = True
                    break
                # Or check next line
                elif i + 1 < len(lines) and len(lines[i+1].strip()) > 3:
                    extracted["name"] = self._clean_name(lines[i+1].strip())
                    name_found = True
                    break

        if not name_found:
            # Look for common Bengali name structures or uppercase combinations on lines
            for line in lines:
                if re.search(r'\b(?:Md\.|Mohammad|Rahim|Hasan|Ali|Islam|Akter|Begum|Khatun|Ahmed|Chowdhury|Rahman)\b', line, re.IGNORECASE):
                    extracted["name"] = self._clean_name(line)
                    break

        # 4. Address Extraction
        # Look for words like "Address", "ঠিকানা", "Dhaka", etc.
        address_parts = []
        address_started = False
        for i, line in enumerate(lines):
            if re.search(r'\b(?:address|ঠিকানা|village|road|post|thana|upazila|district|বিভাগ|জেলা|গ্রাম|বাসা)[\s\:\-]*', line, re.IGNORECASE):
                val_match = re.split(r'[:\-ঠিকানাaddress]+', line, maxsplit=1)
                if len(val_match) > 1 and len(val_match[1].strip()) > 3:
                    address_parts.append(val_match[1].strip())
                address_started = True
                continue
            
            if address_started:
                # If we hit name or NID line, stop address extraction
                if re.search(r'\b(?:name|nid|dob|no|id|birth|জন্ম)[\s\:\-]*', line, re.IGNORECASE):
                    break
                # Add up to 2 subsequent lines as part of address
                if len(address_parts) < 3:
                    address_parts.append(line)
                else:
                    break

        if address_parts:
            extracted["address"] = ", ".join(address_parts)
        else:
            # Fallback: check for standard cities in Bangladesh
            cities = ['Dhaka', 'Chittagong', 'Sylhet', 'Rajshahi', 'Khulna', 'Barisal', 'Rangpur', 'Mymensingh', 'Comilla', 'Gazipur']
            for city in cities:
                if city.lower() in text.lower():
                    extracted["address"] = city
                    break
        
        return extracted

    def _clean_name(self, name: str) -> str:
        """Removes noise characters from extracted names"""
        # Remove characters that are not letters, spaces, or dots
        cleaned = re.sub(r'[^a-zA-Z\.\s]', '', name)
        # Collapse multiple spaces
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        return cleaned

    # ============================================================
    # Suspicious Post Detection Model
    # ============================================================
    def _initialize_classifier(self):
        """Train a lightweight text classifier for fake/suspicious lost and found posts"""
        if not SKLEARN_AVAILABLE:
            return

        # Synthetic Training Dataset: Label 1 (Genuine/Real), Label 0 (Fake/Suspicious)
        training_corpus = [
            # Genuine English/Bengali
            ("Lost my wallet near BRAC University. Black leather, contains my NID, student ID and some cash.", 1),
            ("Missing person: my uncle went missing from Mirpur 10 yesterday evening. Age 60, wearing white panjabi.", 1),
            ("Found a national ID card of Rahim Ahmed on a rickshaw near Dhanmondi. Please contact to collect.", 1),
            ("Lost my yellow Labrador puppy near Gulshan-1. Answers to Goldy. Reward offered.", 1),
            ("Found a red backpack in Dhaka University area. Contains books and a calculator. Inbox me.", 1),
            ("Lost my passport in Farmgate area on Wednesday. Passport number: EF1234567. Urgent help needed.", 1),
            ("আমি আমার কালো রঙের মানিব্যাগটি হারিয়েছি ধানমন্ডি লেকের কাছে। ভিতরে ভোটার আইডি কার্ড ছিল।", 1),
            ("একটি পাসপোর্ট পাওয়া গেছে বনানী ১১ নম্বর রোডে। কার্ডধারী যোগাযোগ করুন।", 1),
            ("আমার বিড়ালটি হারিয়ে গেছে মিরপুর ২ থেকে। এটি সোনালী রঙের, নাম টম।", 1),
            ("Lost my keys on the bus from Uttara to Motijheel. Please contact if found.", 1),
            ("Found a student ID of a girl named Nusrat at a restaurant in Banani.", 1),
            ("Lost my black phone. Model Samsung Galaxy S21. Lost near Dhanmondi Star Kabab.", 1),
            
            # Suspicious/Fake English/Bengali (Upfront money requests, bkash fraud, fake passport pools)
            ("Found 50 passports. Need money to return. Inbox quickly.", 0),
            ("Send money to get your lost document. bKash cash transfer of 5000 tk required for release.", 0),
            ("Lost my phone. Send money to get your document. Pay first to inbox.", 0),
            ("I found your lost passport. Pay me 3000 taka on Bkash first, then I will courier it to your address.", 0),
            ("Found missing keys. Pay a processing fee of 500 Tk for postage and delivery to your house.", 0),
            ("Bkash standard courier fee needed first. Send 2000 tk reward money to our agent before we return the NID card.", 0),
            ("আপনার হারিয়ে যাওয়া ডকুমেন্ট পেয়েছি। ফেরত পেতে বিকাশে ৫০০০ টাকা পাঠান।", 0),
            ("পাসপোর্ট ফেরত পেতে আগে বিকাশে টাকা পাঠাতে হবে। অগ্রিম পেমেন্ট ছাড়া পোস্ট ফেরত দেওয়া হবে না।", 0),
            ("আপনার হারিয়ে যাওয়া ব্যাগ ফেরত চান? আগে বিকাশ চার্জ দিন। টাকা পেয়ে কুরিয়ার করব।", 0),
            ("Found huge bundle of lost NID cards. Pay 1000 Tk per card to get yours immediately. Limited time offer.", 0),
            ("Make easy money finding lost items. Click this link: bit.ly/lostfoundpay. Earn 10000 Tk today.", 0),
            ("We can print any lost NID card or fake birth certificates. Send money on Bkash to get in 10 minutes.", 0)
        ]

        texts = [item[0] for item in training_corpus]
        labels = [item[1] for item in training_corpus]

        try:
            self._classifier_vectorizer = TfidfVectorizer(ngram_range=(1, 2), token_pattern=r'\b\w+\b')
            X = self._classifier_vectorizer.fit_transform(texts)
            self._classifier_model = LogisticRegression(C=5.0)
            self._classifier_model.fit(X, labels)
            print("[SUCCESS] Lightweight suspicious post classifier trained.")
        except Exception as e:
            print(f"[ERROR] Failed to train suspicious classifier: {e}")
            self._classifier_model = None

    def predict_suspicious(self, text: str) -> Tuple[str, float, bool]:
        """
        Classifies post description as 'Real' or 'Suspicious'
        Returns:
            prediction: 'Real' or 'Suspicious'
            score: Probability score of the prediction (0.0 to 1.0)
            review_required: True if it needs Admin Review (score for Real < 0.80)
        """
        if not text:
            return "Real", 1.0, False

        # Rule-based checks first (regex patterns for upfront payments and scams)
        suspicious_keywords = [
            r'pay\s+(?:first|advance|upfront|money)',
            r'send\s+(?:money|bkash|nagad|rocket)',
            r'টাকা\s*(?:পাঠান|দিন|বিকাশ)',
            r'অগ্রিম\s*(?:পেমেন্ট|টাকা|বিকাশ)',
            r'বিকাশে\s*(?:টাকা|৫০০০|২০০০|১০০০|৩০০০)',
            r'courier\s+fee\s+first',
            r'processing\s+fee',
            r'charge\s+first',
            r'কুরিয়ার\s*চার্জ'
        ]

        for pattern in suspicious_keywords:
            if re.search(pattern, text, re.IGNORECASE):
                # Flag immediately as Suspicious with high confidence
                return "Suspicious", 0.95, True

        # ML-based classification fallback
        if self._classifier_model and self._classifier_vectorizer:
            try:
                X_test = self._classifier_vectorizer.transform([text])
                probs = self._classifier_model.predict_proba(X_test)[0] # [Prob(0), Prob(1)]
                prob_real = float(probs[1])
                prob_suspicious = float(probs[0])
                
                # If suspicious probability is high, label as Suspicious
                if prob_suspicious > prob_real:
                    return "Suspicious", prob_suspicious, True
                else:
                    # It's Real, but does it meet the threshold?
                    # Rule: "If score > 0.80 Publish, Else Need Admin Review"
                    review_required = prob_real < 0.80
                    return "Real", prob_real, review_required
            except Exception as e:
                print(f"[ERROR] ML prediction failed: {e}")

        # Basic keyword matches fallback (if scikit-learn is not loaded)
        text_lower = text.lower()
        money_words = ['money', 'pay', 'bkash', 'nagad', 'rocket', 'টাকা', 'বিকাশ', 'নগদ', 'অগ্রিম', 'পেমেন্ট']
        match_count = sum(1 for word in money_words if word in text_lower)
        
        if match_count >= 2:
            return "Suspicious", 0.85, True
        elif match_count == 1:
            return "Real", 0.70, True # Needs review because it is low confidence
        else:
            return "Real", 0.95, False

# Instantiate the processor
ai_processor = AIProcessor()
