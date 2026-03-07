import flwr as fl
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from opacus import PrivacyEngine
from model.fusion import GMISFusionModel
from client.data_loader import ChestXrayDataset

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

class HospitalClient(fl.client.NumPyClient):
    def __init__(self, hospital_id: str, csv_path: str, image_dir: str):
        self.hospital_id = hospital_id
        # Layer 2: The Multi-modal AI Model (Fusion)
        self.model = GMISFusionModel(num_classes=14).to(DEVICE)
        self.criterion = nn.BCEWithLogitsLoss()

        dataset = ChestXrayDataset(csv_path, image_dir, hospital_id)
        self.train_loader = DataLoader(dataset, batch_size=8, shuffle=True) # Reduced batch for BERT

        self.local_distribution = dataset.get_label_distribution()

        # Optimizer for the fusion head and frozen backbones
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=1e-4)
        
        # Differential Privacy (Layer 3)
        self.privacy_engine = PrivacyEngine()
        self.model, self.optimizer, self.train_loader = \
            self.privacy_engine.make_private_with_epsilon(
                module=self.model,
                optimizer=self.optimizer,
                data_loader=self.train_loader,
                epochs=1,
                target_epsilon=1.2,
                target_delta=1e-5,
                max_grad_norm=1.0,
            )

    def get_parameters(self, config):
        return [val.cpu().numpy() for val in self.model.state_dict().values()]

    def set_parameters(self, parameters):
        params_dict = zip(self.model.state_dict().keys(), parameters)
        state_dict = {k: torch.tensor(v) for k, v in params_dict}
        self.model.load_state_dict(state_dict, strict=True)

    def fit(self, parameters, config):
        self.set_parameters(parameters)
        self.model.train()

        total_loss = 0
        for images, notes, vitals, labels in self.train_loader:
            images = images.to(DEVICE)
            vitals = vitals.to(DEVICE)
            labels = labels.to(DEVICE)
            # notes is a list of strings, BERT handles it internally
            
            self.optimizer.zero_grad()
            outputs = self.model(images, notes, vitals)
            loss = self.criterion(outputs, labels)
            loss.backward()
            self.optimizer.step()
            total_loss += loss.item()

        avg_loss = total_loss / len(self.train_loader)
        print(f"[{self.hospital_id}] Fusion Update Complete. Loss: {avg_loss:.4f}")
        
        return self.get_parameters(config={}), len(self.train_loader.dataset), \
               {'loss': avg_loss, 'hospital_id': self.hospital_id}

    def evaluate(self, parameters, config):
        self.set_parameters(parameters)
        self.model.eval()
        total_loss = 0

        with torch.no_grad():
            for images, notes, vitals, labels in self.train_loader:
                images, vitals, labels = images.to(DEVICE), vitals.to(DEVICE), labels.to(DEVICE)
                outputs = self.model(images, notes, vitals)
                loss = self.criterion(outputs, labels)
                total_loss += loss.item()

        return total_loss / len(self.train_loader), \
               len(self.train_loader.dataset), {'loss': total_loss}
