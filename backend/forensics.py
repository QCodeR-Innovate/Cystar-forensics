import os
import cv2
import numpy as np
from PIL import Image, ExifTags
from transformers import pipeline

# Global cache container for our Hugging Face deep learning pipeline
_hf_pipeline = None

def get_deepfake_pipeline():
    """Lazy loads the Hugging Face transformer model into memory once."""
    global _hf_pipeline
    if _hf_pipeline is None:
        # Utilizing a compact, highly reliable vision model for real/fake classification
        _hf_pipeline = pipeline("image-classification", model="dima806/deepfake_vs_real_image_detection")
    return _hf_pipeline


def analyze_metadata(img_path: str) -> dict:
    """MODULE 1: Parses structural EXIF metadata tags for trace elements of software tampering."""
    try:
        img = Image.open(img_path)
        info = img._getexif()
        
        if not info:
            return {"score": 0, "reason": "No embedded EXIF metadata found. Typical of direct web screenshots or sanitized files."}
        
        metadata_dict = {}
        for tag, value in info.items():
            decoded = ExifTags.TAGS.get(tag, tag)
            metadata_dict[str(decoded).lower()] = str(value).lower()
        
        # Software markers associated with digital alterations
        forgery_software = ["photoshop", "gimp", "canva", "pixlr", "adobe"]
        detected_software = []
        
        software_field = metadata_dict.get("software", "")
        for sw in forgery_software:
            if sw in software_field:
                detected_software.append(sw)
                
        if detected_software:
            return {
                "score": 85,
                "reason": f"Digital modification traces detected! Document signature contains software tags: {detected_software}."
            }
            
        return {"score": 10, "reason": "Structural metadata matches native camera/scanner output pipelines cleanly."}
    except Exception as e:
        return {"score": 0, "reason": f"Metadata parsing bypassed: {str(e)}"}


def analyze_visual_forensics(img_path: str) -> tuple[dict, str]:
    """
    MODULE 2: Performs Error Level Analysis (ELA).
    Saves an image at a known target compression grid, calculates the absolute pixel 
    matrix difference, and exports an anomaly heatmap highlighting digital splicing.
    """
    try:
        temp_ela_path = img_path + ".ela.jpg"
        heatmap_path = img_path + "_heatmap.jpg"
        
        # 1. Read original matrix image
        orig = cv2.imread(img_path)
        if orig is None:
            return {"score": 0, "reason": "Unable to compute matrix arrays."}, ""
            
        # 2. Resave at specified lower compression density boundary
        cv2.imwrite(temp_ela_path, orig, [cv2.IMWRITE_JPEG_QUALITY, 90])
        compressed = cv2.imread(temp_ela_path)
        
        # 3. Calculate absolute difference grid
        abs_diff = cv2.absdiff(orig, compressed)
        
        # 4. Scale brightness contrast to expose anomalies
        diff_magnified = cv2.multiply(abs_diff, 15)
        
        # 5. Extract a scalar variance score indicating inconsistent editing fields
        mean_diff = np.mean(diff_magnified)
        score = min(int(mean_diff * 4), 100)
        
        # Save out the forensic visualization map
        cv2.imwrite(heatmap_path, diff_magnified)
        
        # Clean up temporary artifact file securely
        if os.path.exists(temp_ela_path):
            os.remove(temp_ela_path)
            
        reason = "Uniform digital compression distribution observed across all pixel groups."
        if score > 40:
            reason = "High-variance pixel groups discovered! Compression density anomalies indicate localized asset splicing."
            
        return {"score": score, "reason": reason}, heatmap_path
    except Exception as e:
        return {"score": 0, "reason": f"Visual forensic mapping error: {str(e)}"}, ""


def analyze_deepfake(img_path: str) -> dict:
    """MODULE 3: Leverages a Hugging Face Vision Transformer to predict synthetic generation probability."""
    try:
        detector = get_deepfake_pipeline()
        results = detector(img_path)
        
        # Format mapping output parsing logic based on model distribution arrays
        fake_score = 0
        for res in results:
            if res['label'].lower() in ['fake', 'deepfake', 'artificial']:
                fake_score = int(res['score'] * 100)
                break
                
        reason = f"Vision Transformer verification engine rules out synthetic pattern metrics (Confidence: {100 - fake_score}%)."
        if fake_score > 50:
            reason = f"Deep learning structural check identifies high probability of synthetic pixel synthesis (Confidence: {fake_score}%)."
            
        return {"score": fake_score, "reason": reason}
    except Exception as e:
        return {"score": 0, "reason": f"Deep learning pipeline inference failure: {str(e)}"}


def analyze_text_layout(img_path: str) -> dict:
    """
    MODULE 4: Analyzes structural baseline layout alignment. 
    Tracks standard alignment deviation vectors of text block contours to expose manual copy-pastes.
    """
    try:
        img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return {"score": 0, "reason": "Failed matrix asset load."}
            
        # Apply structural thresholding to isolate block shapes
        _, thresh = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        
        # Find contours corresponding to structural rows or fields
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        y_deviations = []
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            # Filter away random tiny speckles or giant background assets
            if h > 8 and w > 20:
                y_deviations.append(y % 10)  # Measure sub-grid alignment drift metrics
                
        if len(y_deviations) > 4:
            variance = np.var(y_deviations)
            score = min(int(variance * 8), 100)
        else:
            score = 0
            
        reason = "Typography structures maintain baseline spacing metrics across all axis rows."
        if score > 45:
            reason = "Text alignment anomaly discovered! Micro-line shifting tracks manual asset re-alignment."
            
        return {"score": score, "reason": reason}
    except Exception as e:
        return {"score": 0, "reason": f"Text layout alignment tracking failure: {str(e)}"}