import torch
import torch.nn as nn
import torchvision.models as models

class ChestXrayCNN(nn.Module):
    def __init__(self, num_classes=14, pretrained=True):
        super().__init__()

        # Load ResNet18 pretrained on ImageNet
        # We use it as a feature extractor — transfer learning
        self.backbone = models.resnet18(pretrained=pretrained)

        # Replace the final classification layer
        # ResNet18 final layer: 512 → 1000 (ImageNet classes)
        # We change it to: 512 → 14 (chest pathologies)
        in_features = self.backbone.fc.in_features
        self.backbone.fc = nn.Identity()   # Remove original classifier

        # Our custom head
        self.classifier = nn.Sequential(
            nn.Dropout(0.3),
            nn.Linear(in_features, 256),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(256, num_classes)
            # No sigmoid here — we use BCEWithLogitsLoss which applies it internally
        )

    def forward(self, x):
        features = self.backbone(x)       # (batch, 512)
        logits = self.classifier(features) # (batch, 14)
        return logits

    def get_features(self, x):
        """Returns intermediate 512-dim embedding — used by fusion layer."""
        return self.backbone(x)
