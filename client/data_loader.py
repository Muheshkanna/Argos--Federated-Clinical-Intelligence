import pandas as pd
import numpy as np
from PIL import Image
from torch.utils.data import Dataset
import torchvision.transforms as transforms
import os

# 14 pathology classes
LABELS = [
    'Atelectasis','Cardiomegaly','Effusion','Infiltration',
    'Mass','Nodule','Pneumonia','Pneumothorax','Consolidation',
    'Edema','Emphysema','Fibrosis','Pleural_Thickening','Hernia'
]

# Hospital splits by patient ID ranges (30,805 total patients)
HOSPITAL_SPLITS = {
    'hospital_1': (1,     10268),   # ~33% of patients
    'hospital_2': (10269, 20535),   # ~33% of patients
    'hospital_3': (20536, 30805),   # ~33% of patients
}

class ChestXrayDataset(Dataset):
    def __init__(self, csv_path, image_dir, hospital_id, transform=None):
        """
        hospital_id: 'hospital_1', 'hospital_2', or 'hospital_3'
        """
        df = pd.read_csv(csv_path)

        # Split by patient ID — critical for federated simulation
        # Patient ID format in NIH dataset: 00000001_000.png -> patient 1
        df['Patient_ID'] = df['Image Index'].str.split('_').str[0].astype(int)

        low, high = HOSPITAL_SPLITS[hospital_id]
        self.df = df[(df['Patient_ID'] >= low) & (df['Patient_ID'] <= high)].reset_index(drop=True)

        self.image_dir = image_dir
        self.transform = transform or self._default_transform()

        # Parse multi-label string into binary vector
        # NIH format: "Atelectasis|Effusion" or "No Finding"
        self.labels = self._parse_labels()

        print(f"[{hospital_id}] Loaded {len(self.df)} images, "
              f"{self.df['Patient_ID'].nunique()} unique patients")

    def _parse_labels(self):
        labels = np.zeros((len(self.df), 14), dtype=np.float32)
        for i, finding_str in enumerate(self.df['Finding Labels']):
            if finding_str != 'No Finding':
                for finding in finding_str.split('|'):
                    if finding in LABELS:
                        labels[i, LABELS.index(finding)] = 1.0
        return labels

    def _default_transform(self):
        return transforms.Compose([
            transforms.Resize((224, 224)),       # ResNet18 expects 224x224
            transforms.Grayscale(num_output_channels=3),  # ResNet needs 3 channels
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],      # ImageNet normalization
                std=[0.229, 0.224, 0.225]
            )
        ])

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        img_name = self.df.iloc[idx]['Image Index']
        img_path = os.path.join(self.image_dir, img_name)
        image = Image.open(img_path).convert('RGB')

        if self.transform:
            image = self.transform(image)

        label = self.labels[idx]
        return image, label

    def get_label_distribution(self):
        """
        Returns probability distribution over 14 classes.
        Used by Layer 4 drift detection.
        """
        label_counts = self.labels.sum(axis=0)
        total = label_counts.sum()
        if total == 0:
            return np.ones(14) / 14
        return label_counts / total
