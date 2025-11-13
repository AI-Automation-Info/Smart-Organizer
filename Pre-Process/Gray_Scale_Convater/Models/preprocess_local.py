# preprocess_local.py
import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

def deskew_hough(image, min_angle_deg=0.5, max_angle_deg=15.0, debug=False):
    """
    Robust deskew using Hough line transform on edges.
    - Finds the dominant angle of near-horizontal lines and rotates accordingly.
    - Returns the rotated image or the original if detection is unreliable.
    """
    # Work on a smaller copy for speed when image is huge
    H, W = image.shape[:2]
    small = image
    scale = 1.0
    max_side = max(H, W)
    if max_side > 1600:
        scale = 1600.0 / max_side
        small = cv2.resize(image, (int(W*scale), int(H*scale)), interpolation=cv2.INTER_AREA)

    # Edge detection
    blur = cv2.GaussianBlur(small, (5, 5), 0)
    edges = cv2.Canny(blur, 50, 150, apertureSize=3)

    # Hough line detection
    lines = cv2.HoughLinesP(edges, rho=1, theta=np.pi/180, threshold=100,
                            minLineLength=int(min(small.shape) * 0.25), maxLineGap=20)
    if lines is None:
        if debug:
            print("deskew_hough: no lines found -> skipping deskew")
        return image

    # Collect angles of mostly-horizontal lines
    angles = []
    for line in lines:
        x1, y1, x2, y2 = line[0]
        dx = x2 - x1
        dy = y2 - y1
        if dx == 0:
            continue
        ang = np.degrees(np.arctan2(dy, dx))
        # keep angles near horizontal
        if abs(ang) < 45:
            angles.append(ang)

    if not angles:
        if debug:
            print("deskew_hough: no horizontal-like lines -> skipping deskew")
        return image

    median_angle = float(np.median(angles))  # robust central angle
    # median_angle is the angle of lines in degrees (positive = slanted down to the right)

    if debug:
        print(f"deskew_hough: median detected angle = {median_angle:.3f}° (lines).")

    # Only apply deskew when angle is within reliable range
    if abs(median_angle) < min_angle_deg or abs(median_angle) > max_angle_deg:
        if debug:
            print("deskew_hough: angle out of reliable bounds -> skipping deskew")
        return image

    # We rotate by the negative of the detected angle to make lines horizontal
    angle_to_apply = -median_angle
    # Cap the angle to avoid wild rotations
    angle_to_apply = max(-max_angle_deg, min(max_angle_deg, angle_to_apply))

    # Rotate full-size image
    (H, W) = image.shape[:2]
    center = (W // 2, H // 2)
    M = cv2.getRotationMatrix2D(center, angle_to_apply, 1.0)
    rotated = cv2.warpAffine(image, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    if debug:
        print(f"deskew_hough: applied rotation = {angle_to_apply:.3f}°")

    return rotated


# ==== USER SETTINGS ====
input_path = "/Users/jeetbiswas/Desktop/Smart-Organizer/Pre-Process/Gray_Scale_Convater/Images/medical_image.jpg"
out_gray = "/Users/jeetbiswas/Desktop/Smart-Organizer/Pre-Process/Gray_Scale_Convater/Images/gray_opencv.png"
out_thresh = "/Users/jeetbiswas/Desktop/Smart-Organizer/Pre-Process/Gray_Scale_Convater/Images/threshold_opencv1.png"

# ---- STEP 1: Load image with Pillow, resize, basic cleanup ----
pil_img = Image.open(input_path)

# Increase to 2000px width if you want more detail (safe now with deskew_hough)
new_width = 2000
new_height = int(pil_img.height * (new_width / pil_img.width))
pil_img = pil_img.resize((new_width, new_height))

# Small median filter to remove speckles
pil_img = pil_img.filter(ImageFilter.MedianFilter(size=3))

# Slightly increase contrast to help thresholding
pil_img = ImageEnhance.Contrast(pil_img).enhance(1.4)

# ---- STEP 2: Convert to OpenCV grayscale array ----
cv_img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2GRAY)

# ---- STEP 3: Deskew using the robust Hough-based function ----
# Set debug=True to print detected angle each run
cv_img = deskew_hough(cv_img, min_angle_deg=0.6, max_angle_deg=15.0, debug=True)

# ---- STEP 4: Save deskewed grayscale for inspection ----
cv2.imwrite(out_gray, cv_img)
print("Saved grayscale:", out_gray)

# ---- STEP 5: Adaptive threshold (black & white) ----
thresh = cv2.adaptiveThreshold(
    cv_img,
    255,
    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
    cv2.THRESH_BINARY,
    15,
    8
)
cv2.imwrite(out_thresh, thresh)
print("Saved thresholded:", out_thresh)
