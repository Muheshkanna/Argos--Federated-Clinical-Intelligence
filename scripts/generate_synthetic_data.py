import os
import pandas as pd
import numpy as np
from PIL import Image
import random

def generate_synthetic_data(num_samples=30000): # Match HOSPITAL_SPLITS
    # 1. Setup Directories
    data_dir = "data"
    image_dir = os.path.join(data_dir, "images")
    os.makedirs(image_dir, exist_ok=True)
    
    print(f"Generating synthetic data in {data_dir}...")
    
    # 2. Generate CSV (xray.csv)
    # Expected columns by ChestXrayDataset: 'Image Index', 'Finding Labels'
    # Expected format for 'Image Index': '00000001_000.png' (prefix is patient ID)
    
    labels_list = [
        'Atelectasis','Cardiomegaly','Effusion','Infiltration',
        'Mass','Nodule','Pneumonia','Pneumothorax','Consolidation',
        'Edema','Emphysema','Fibrosis','Pleural_Thickening','Hernia'
    ]
    
    data = []
    # Using 1-30000 for patient IDs to cover all hospital splits
    for i in range(1, num_samples + 1):
        patient_id = i
        image_name = f"{patient_id:08d}_000.png"
        
        # Randomly pick 0-3 findings
        num_findings = random.randint(0, 3)
        if num_findings == 0:
            findings = "No Finding"
        else:
            findings = "|".join(random.sample(labels_list, num_findings))
            
        data.append({
            "Image Index": image_name,
            "Finding Labels": findings
        })
        
        # Every 1000, save a placeholder image (we only need enough to avoid FileNotFoundError)
        # Actually, let's just generate a few and reuse them or generate a small count
        if i % 1000 == 0:
            print(f"Progress: {i}/{num_samples}")

    df = pd.DataFrame(data)
    csv_path = os.path.join(data_dir, "xray.csv")
    df.to_csv(csv_path, index=False)
    print(f"CSV saved to {csv_path}")

    # 3. Generate a few placeholder images
    # We only need enough images to satisfy the dataloader's Image.open(path)
    # Let's generate a batch of images that the dataset expects.
    # To save space/time, we'll only generate the images actually indexed in the first few rounds or just a fixed set.
    # Actually, the dataset expects the image for EVERY row in the CSV.
    # To be safe without filling disk, let's just create 50 unique images and symlink/copy or just map indices.
    # Simpler: Create a single placeholder.png and copy it.
    
    placeholder_path = os.path.join(image_dir, "placeholder.png")
    img = Image.fromarray(np.uint8(np.random.randint(0, 255, (224, 224))), 'L')
    img.save(placeholder_path)
    
    print("Creating placeholder image copies...")
    # Just creating 100 for PoC to see if it works without error
    for row in data[:500]: # First 500 patients
        target = os.path.join(image_dir, row["Image Index"])
        if not os.path.exists(target):
            img.save(target)
            
    print("Synthetic data generation complete.")

if __name__ == "__main__":
    generate_synthetic_data()
