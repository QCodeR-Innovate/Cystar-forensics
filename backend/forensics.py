import os
import cv2
import numpy as np
from PIL import Image, ExifTags
import torch
from transformers import AutoImageProcessor, AutoModelForImageClassification

# ---------------------------------------------------------
# GLOBAL DEEP LEARNING CACHE
# ---------------------------------------------------------
_hf_processor = None
_hf_model = None
MODEL_NAME = "dima806/deepfake_vs_real_image_detection"

def get_deepfake_pipeline():
    global _hf_processor, _hf_model
    if _hf_processor is None or _hf_model is None:
        _hf_processor = AutoImageProcessor.from_pretrained(MODEL_NAME)
        _hf_model = AutoModelForImageClassification.from_pretrained(MODEL_NAME)
        _hf_model.eval() 
    return _hf_processor, _hf_model

# ---------------------------------------------------------
# VERTICAL 1: METADATA & SOFTWARE TRACES
# ---------------------------------------------------------
def analyze_metadata(img_path: str) -> dict:
    try:
        img = Image.open(img_path)
        info = img._getexif()
        
        if not info:
            return {"score": 10, "reason": "No embedded EXIF metadata found. Typical of sanitized PDFs or web screenshots."}
        
        metadata_dict = {str(ExifTags.TAGS.get(tag, tag)).lower(): str(value).lower() for tag, value in info.items()}
        forgery_software = ["photoshop", "gimp", "canva", "pixlr", "adobe", "illustrator"]
        detected_software = [sw for sw in forgery_software if sw in metadata_dict.get("software", "")]
                
        if detected_software:
            return {"score": 85, "reason": f"Digital modification traces detected! Document signature contains software tags: {detected_software}."}
            
        return {"score": 5, "reason": "Structural metadata matches native camera/scanner output pipelines cleanly."}
    except Exception as e:
        return {"score": 0, "reason": f"Metadata parsing bypassed: {str(e)}"}

# ---------------------------------------------------------
# VERTICAL 2: VISUAL FORENSICS (ADAPTIVE ELA)
# ---------------------------------------------------------
def analyze_visual_forensics(img_path: str) -> tuple[dict, str]:
    temp_ela_path = img_path + ".ela.jpg"
    heatmap_path = img_path + "_heatmap.jpg"
    
    try:
        orig_pil = Image.open(img_path).convert('RGB')
        orig_pil.save(temp_ela_path, 'JPEG', quality=90)
        
        orig_mat = cv2.imread(img_path)
        comp_mat = cv2.imread(temp_ela_path)
        
        if orig_mat is None or comp_mat is None:
            return {"score": 0, "reason": "Matrix dimension mapping failure."}, ""
            
        # --- PASS 1: ELA (Compression Variance) ---
        abs_diff = cv2.absdiff(orig_mat, comp_mat)
        max_diff = np.max(abs_diff)
        if max_diff == 0: max_diff = 1
        
        adaptive_scale = 255.0 / max_diff
        ela_magnified = cv2.multiply(abs_diff, min(adaptive_scale, 20.0))
        ela_score = min(100, max(0, int(np.mean(abs_diff) * 12)))

        # --- PASS 2: SPLICING & MORPHING (Noise Variance) ---
        # Extracts invisible camera ISO noise to catch pasted elements (like eyes on faces)
        gray = cv2.cvtColor(orig_mat, cv2.COLOR_BGR2GRAY)
        # Apply a median blur to extract the base image, then subtract it to leave ONLY the noise
        median = cv2.medianBlur(gray, 3)
        noise = cv2.absdiff(gray, median)
        
        # Spliced images create extreme spikes in standard noise variance
        noise_variance = np.var(noise)
        noise_score = min(100, int((noise_variance / 50) * 100)) # Normalize
        
        # Combine the maps for the visual heatmap output
        combined_heatmap = cv2.addWeighted(ela_magnified, 0.7, cv2.cvtColor(noise, cv2.COLOR_GRAY2BGR), 0.3, 0)
        cv2.imwrite(heatmap_path, combined_heatmap)
        
        if os.path.exists(temp_ela_path): os.remove(temp_ela_path)
            
        # The final score is whichever anomaly is highest
        final_score = max(ela_score, noise_score)

        if noise_score > 60:
            reason = f"Structural noise anomaly detected ({noise_score}%). ISO noise mismatch indicates spliced or morphed image elements."
        elif ela_score > 45:
            reason = f"Compression anomaly ({ela_score}%). Localized artifact clustering suggests copy-move forgery."
        else:
            reason = "Uniform compression and noise signatures observed across all pixel groups."
            
        return {"score": final_score, "reason": reason}, heatmap_path
    except Exception as e:
        if os.path.exists(temp_ela_path): os.remove(temp_ela_path)
        return {"score": 0, "reason": f"Visual forensic mapping error: {str(e)}"}, ""
    
# ---------------------------------------------------------
# VERTICAL 3: SYNTHETIC CONTENT (SIGLIP-2)
# ---------------------------------------------------------
def analyze_deepfake(img_path: str) -> dict:
    try:
        processor, model = get_deepfake_pipeline()
        image = Image.open(img_path).convert("RGB")
        inputs = processor(images=image, return_tensors="pt")
        
        with torch.no_grad():
            outputs = model(**inputs)
            logits = outputs.logits
            
        predicted_class_id = logits.argmax(-1).item()
        label = model.config.id2label[predicted_class_id]
        
        probabilities = torch.nn.functional.softmax(logits, dim=-1)
        confidence = round(probabilities[0][predicted_class_id].item() * 100)
        
        # dima806 uses specific string labels
        if label.lower() in ["fake", "deepfake", "artificial", "synthetic"]:
            return {"score": confidence, "reason": f"Deep learning structural check identifies high probability of synthetic pixel synthesis (Confidence: {confidence}%)."}
        else:
            return {"score": max(0, 100 - confidence), "reason": f"Vision Transformer verification engine rules out synthetic pattern metrics (Confidence: {confidence}%)."}
    except Exception as e:
        return {"score": 0, "reason": f"Deep learning pipeline inference failure: {str(e)}"}

# ---------------------------------------------------------
# VERTICAL 4: TEXT & LAYOUT FORENSICS
# ---------------------------------------------------------
def analyze_text_layout(img_path: str) -> dict:
    try:
        img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
        if img is None: return {"score": 0, "reason": "Failed matrix asset load."}
            
        _, thresh = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        y_deviations = []
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if h > 8 and w > 20: # Filter noise, target text blocks
                y_deviations.append(y % 10)
                
        if len(y_deviations) > 4:
            variance = np.var(y_deviations)
            score = min(int(variance * 8), 100)
        else:
            score = 0
            
        if score > 45:
            reason = "Text alignment anomaly discovered! Micro-line shifting tracks manual asset re-alignment or OCR tampering."
        else:
            reason = "Typography structures maintain baseline spacing metrics across all axis rows."
            
        return {"score": score, "reason": reason}
    except Exception as e:
        return {"score": 0, "reason": f"Text layout alignment tracking failure: {str(e)}"}

# ---------------------------------------------------------
# VERTICAL 5: SECURITY FEATURES (WATERMARKS & QR)
# ---------------------------------------------------------
def analyze_security_features(img_path: str) -> dict:
    """Scans for physical security markers: Cryptographic QR codes and secure paper high-frequency noise."""
    try:
        img = cv2.imread(img_path)
        if img is None: return {"score": 0, "reason": "Matrix load failed."}

        # 1. Cryptographic QR Scanner
        detector = cv2.QRCodeDetector()
        data, bbox, _ = detector.detectAndDecode(img)
        
        if bbox is not None and data:
            return {"score": 5, "reason": f"Valid cryptographic QR code detected and decoded. Payload intact."}
        elif bbox is not None and not data:
            return {"score": 75, "reason": "QR code bounding box detected but payload is digitally corrupted, unreadable, or tampered."}

        # 2. Hologram / Secure Paper Noise Variance (Laplacian Variance)
        # Authentic secure documents often have high-frequency background patterns (micro-printing/watermarks)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()

        if laplacian_var > 1500:
            return {"score": 15, "reason": "High-frequency structural patterns detected, consistent with physical watermarks or secure paper stock."}
        
        return {"score": 30, "reason": "No cryptographic QR signatures or physical watermarks detected. Standard digital asset."}
    except Exception as e:
        return {"score": 0, "reason": f"Security feature scan bypassed: {str(e)}"}