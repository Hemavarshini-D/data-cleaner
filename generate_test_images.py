import os
import random
from PIL import Image, ImageDraw, ImageFont

folder = r"C:\Users\JEYANTH\OneDrive\Documents\jeyanth project\ai_file_sorter\Test_Images"
os.makedirs(folder, exist_ok=True)

test_data = [
    ("IMG_" + str(random.randint(1000, 9999)) + ".png", "Financial Report Quarter One"),
    ("Screenshot_" + str(random.randint(10000, 99999)) + ".png", "Machine Learning AI System"),
    ("WhatsApp_Image_" + str(random.randint(100, 999)) + ".jpg", "Meeting Notes Friday Sync"),
    ("DSC_" + str(random.randint(1000, 9999)) + ".png", "Project Genesis Blueprint"),
    ("Upload_" + str(random.randint(1000, 9999)) + ".png", "Invoice Cloud Services June")
]

try:
    # Try to load a larger Windows default font so the AI can easily read it
    font = ImageFont.truetype("arial.ttf", 45)
except:
    font = ImageFont.load_default()

for filename, text in test_data:
    img = Image.new('RGB', (800, 200), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((40, 80), text, fill=(0, 0, 0), font=font)
    filepath = os.path.join(folder, filename)
    img.save(filepath)

print(f"Success! Created {len(test_data)} test images in {folder}")
