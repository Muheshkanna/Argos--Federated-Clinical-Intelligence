import pandas as pd
import numpy as np
from PIL import Image
from torch.utils.data import Dataset
import torchvision.transforms as transforms
import os

from client.synthetic_vitals import generate_vitals

LABELS = [
    'Atelectasis','Cardiomegaly','Effusion','Infiltration',
    'Mass','Nodule','Pneumonia','Pneumothorax','Consolidation',
    'Edema','Emphysema','Fibrosis','Pleural_Thickening','Hernia'
]

HOSPITAL_SPLITS = {
    'hospital_1': (1,     10268),
    'hospital_2': (10269, 20535),
    'hospital_3': (20536, 30805),
}

class ChestXrayDataset(Dataset):
    def __init__(self, csv_path, image_dir, hospital_id, transform=None):
        df = pd.read_csv(csv_path)
        df['Patient_ID'] = df['Image Index'].str.split('_').str[0].astype(int)
        
        low, high = HOSPITAL_SPLITS[hospital_id]
        smoke_test = os.getenv("ARGOS_SMOKE_TEST", "").lower() in ("1", "true", "yes")
        if smoke_test:
            # Opt-in smoke test only: reuse existing images on disk when hospital_2/3 images are missing.
            # Metrics produced in smoke-test mode are NOT valid model results.
            available = df[df['Image Index'].apply(lambda name: os.path.isfile(os.path.join(image_dir, str(name))))]
            hospital_keys = list(HOSPITAL_SPLITS.keys())
            shard_idx = hospital_keys.index(hospital_id) if hospital_id in hospital_keys else 0
            max_samples = max(1, int(os.getenv("ARGOS_SMOKE_MAX_SAMPLES", "16")))
            self.df = available.iloc[shard_idx::len(hospital_keys)].head(max_samples).reset_index(drop=True)
            print(f"[{hospital_id}] SMOKE TEST MODE: loaded {len(self.df)} existing-image samples (NOT valid results).")
        else:
            self.df = df[(df['Patient_ID'] >= low) & (df['Patient_ID'] <= high)].reset_index(drop=True)
        
        self.image_dir = image_dir
        self.transform = transform or self._default_transform()
        self.labels = self._parse_labels()
        
        # Multi-modal enhancements
        self.vitals = generate_vitals(len(self.df))
        self.notes = self._generate_notes()

        print(f"[{hospital_id}] Multi-modal data loaded: {len(self.df)} cases.")

    def _parse_labels(self):
        labels = np.zeros((len(self.df), 14), dtype=np.float32)
        for i, finding_str in enumerate(self.df['Finding Labels']):
            if finding_str != 'No Finding':
                for finding in finding_str.split('|'):
                    if finding in LABELS:
                        labels[i, LABELS.index(finding)] = 1.0
        return labels

    def _generate_notes(self):
        """Mock clinical notes based on labels for BERT."""
        notes = []
        for findings in self.df['Finding Labels']:
            if findings == 'No Finding':
                notes.append("Normal chest X-ray. No acute cardiopulmonary findings.")
            else:
                findings_list = findings.split('|')
                notes.append(f"Clinical history: suspect {findings_list[0].lower()}. Findings: {', '.join(findings_list).lower()}. Follow-up advised.")
        return notes

    def _default_transform(self):
        return transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.Grayscale(num_output_channels=3),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        img_name = self.df.iloc[idx]['Image Index']
        img_path = os.path.join(self.image_dir, img_name)
        image = Image.open(img_path).convert('RGB')
        
        if self.transform:
            image = self.transform(image)

        return (
            image,                # CNN input
            self.notes[idx],       # BERT input
            self.vitals[idx],      # LSTM input
            self.labels[idx]       # Label
        )

    def get_label_distribution(self):
        label_counts = self.labels.sum(axis=0)
        total = label_counts.sum()
        if total == 0: return np.ones(14) / 14
        return label_counts / total
