import torch
import torch.nn as nn
from model.cnn import ChestXrayCNN
from model.nlp import ClinicalNLPModel
from model.vitals_lstm import VitalsLSTM

class GMISFusionModel(nn.Module):
    def __init__(self, num_classes=14):
        super().__init__()
        self.cnn = ChestXrayCNN(num_classes=num_classes)
        self.nlp = ClinicalNLPModel(num_classes=num_classes)
        self.lstm = VitalsLSTM(num_classes=num_classes)

        # Fusion layer: combine all three embeddings
        # CNN: 512, NLP: 768, LSTM: 128 → total: 1408
        self.fusion = nn.Sequential(
            nn.Linear(512 + 768 + 128, 512),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(512, num_classes)
        )

    def forward(self, image, text_list, vitals):
        cnn_feat = self.cnn.get_features(image)         # (batch, 512)
        _, nlp_feat = self.nlp(text_list)               # (batch, 768)
        _, lstm_feat = self.lstm(vitals)                 # (batch, 128)

        combined = torch.cat([cnn_feat, nlp_feat, lstm_feat], dim=1)  # (batch, 1408)
        return self.fusion(combined)                     # (batch, 14)
