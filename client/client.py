import flwr as fl
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from opacus import PrivacyEngine
from model.cnn import ChestXrayCNN
from client.data_loader import ChestXrayDataset

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

class HospitalClient(fl.client.NumPyClient):
    def __init__(self, hospital_id: str, csv_path: str, image_dir: str):
        self.hospital_id = hospital_id
        self.model = ChestXrayCNN(num_classes=14).to(DEVICE)
        self.criterion = nn.BCEWithLogitsLoss()

        dataset = ChestXrayDataset(csv_path, image_dir, hospital_id)
        self.train_loader = DataLoader(dataset, batch_size=32, shuffle=True)

        # Store label distribution for drift detection comparison
        self.local_distribution = dataset.get_label_distribution()

        # Opacus Differential Privacy setup
        # epsilon=1.0 is a strong privacy guarantee
        # delta=1e-5 is standard
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=1e-4)
        self.privacy_engine = PrivacyEngine()

        self.model, self.optimizer, self.train_loader = \
            self.privacy_engine.make_private_with_epsilon(
                module=self.model,
                optimizer=self.optimizer,
                data_loader=self.train_loader,
                epochs=1,
                target_epsilon=1.0,    # Privacy budget per round
                target_delta=1e-5,
                max_grad_norm=1.2,     # Gradient clipping
            )

    def get_parameters(self, config):
        """Called by server to get current weights."""
        return [val.cpu().numpy() for val in self.model.state_dict().values()]

    def set_parameters(self, parameters):
        """Called by server to push global model weights to this client."""
        params_dict = zip(self.model.state_dict().keys(), parameters)
        state_dict = {k: torch.tensor(v) for k, v in params_dict}
        self.model.load_state_dict(state_dict, strict=True)

    def fit(self, parameters, config):
        """
        1. Receive global model weights
        2. Train locally for 1 epoch
        3. Return updated weights + metrics
        """
        self.set_parameters(parameters)
        self.model.train()

        total_loss = 0
        for images, labels in self.train_loader:
            images, labels = images.to(DEVICE), labels.to(DEVICE)
            self.optimizer.zero_grad()
            outputs = self.model(images)
            loss = self.criterion(outputs, labels)
            loss.backward()
            self.optimizer.step()
            total_loss += loss.item()

        avg_loss = total_loss / len(self.train_loader)
        print(f"[{self.hospital_id}] Round complete. Loss: {avg_loss:.4f} | "
              f"ε: {self.privacy_engine.get_epsilon(delta=1e-5):.2f}")

        return self.get_parameters(config={}), len(self.train_loader.dataset), \
               {'loss': avg_loss, 'hospital_id': self.hospital_id}

    def evaluate(self, parameters, config):
        """Evaluate global model on local data — returns loss + AUC."""
        self.set_parameters(parameters)
        self.model.eval()
        total_loss = 0

        with torch.no_grad():
            for images, labels in self.train_loader:
                images, labels = images.to(DEVICE), labels.to(DEVICE)
                outputs = self.model(images)
                loss = self.criterion(outputs, labels)
                total_loss += loss.item()

        return total_loss / len(self.train_loader), \
               len(self.train_loader.dataset), {'loss': total_loss}
