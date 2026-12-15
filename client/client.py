import flwr as fl
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from opacus import PrivacyEngine
from opacus.validators import ModuleValidator
from model.fusion import GMISFusionModel
from client.data_loader import ChestXrayDataset

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

class HospitalClient(fl.client.NumPyClient):
    def __init__(self, hospital_id: str, csv_path: str, image_dir: str):
        self.hospital_id = hospital_id
        # Layer 2: The Multi-modal AI Model (Fusion)
        raw_model = GMISFusionModel(num_classes=14)
        # Opacus 1.4.0's ModuleValidator.fix calls torch.load without weights_only=False (PyTorch 2.6+ default)
        orig_torch_load = torch.load
        torch.load = lambda *args, **kwargs: orig_torch_load(*args, **{**kwargs, "weights_only": kwargs.get("weights_only", False)})
        try:
            self.model = ModuleValidator.fix(raw_model).to(DEVICE)
        finally:
            torch.load = orig_torch_load

        # Freeze unused sub-model classifier heads so Opacus computes per-sample gradients for every trainable param
        for unused_head in (self.model.cnn.classifier, self.model.nlp.classifier, self.model.lstm.classifier):
            for param in unused_head.parameters():
                param.requires_grad = False

        self.criterion = nn.BCEWithLogitsLoss()

        dataset = ChestXrayDataset(csv_path, image_dir, hospital_id)
        self.train_loader = DataLoader(dataset, batch_size=8, shuffle=True) # Reduced batch for BERT

        self.local_distribution = dataset.get_label_distribution()

        # Optimizer for the trainable fusion head and backbones
        self.optimizer = torch.optim.Adam(
            [p for p in self.model.parameters() if p.requires_grad],
            lr=1e-4,
        )
        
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
        steps = 0
        for images, notes, vitals, labels in self.train_loader:
            if len(images) == 0:
                continue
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
            steps += 1

        avg_loss = total_loss / max(1, steps)
        print(f"[{self.hospital_id}] Fusion Update Complete. Loss: {avg_loss:.4f}")
        
        return self.get_parameters(config={}), len(self.train_loader.dataset), \
               {'loss': avg_loss, 'hospital_id': self.hospital_id}

    def evaluate(self, parameters, config):
        self.set_parameters(parameters)
        self.model.eval()
        total_loss = 0
        steps = 0

        with torch.no_grad():
            for images, notes, vitals, labels in self.train_loader:
                if len(images) == 0:
                    continue
                images, vitals, labels = images.to(DEVICE), vitals.to(DEVICE), labels.to(DEVICE)
                outputs = self.model(images, notes, vitals)
                loss = self.criterion(outputs, labels)
                total_loss += loss.item()
                steps += 1

        return total_loss / max(1, steps), \
               len(self.train_loader.dataset), {'loss': total_loss}
