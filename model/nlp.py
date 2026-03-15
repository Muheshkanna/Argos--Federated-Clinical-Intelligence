import torch
import torch.nn as nn
from transformers import AutoTokenizer, AutoModel

class ClinicalNLPModel(nn.Module):
    def __init__(self, num_classes=14):
        super().__init__()
        model_name = "emilyalsentzer/Bio_ClinicalBERT"

        # This downloads ~400MB — do once, cache locally
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.bert = AutoModel.from_pretrained(model_name)

        # Freeze BERT weights — only train the classifier head
        # For a hackathon PoC this saves hours of compute
        for param in self.bert.parameters():
            param.requires_grad = False

        # ClinicalBERT output dim: 768
        self.classifier = nn.Sequential(
            nn.Linear(768, 256),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(256, num_classes)
        )

    def forward(self, text_list: list):
        """
        text_list: list of strings (clinical notes)
        Returns: (batch, 14) logits AND (batch, 768) embeddings
        """
        encoded = self.tokenizer(
            text_list,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors='pt'
        )
        outputs = self.bert(**encoded)

        # Use [CLS] token representation as sentence embedding
        cls_embedding = outputs.last_hidden_state[:, 0, :]  # (batch, 768)
        logits = self.classifier(cls_embedding)
        return logits, cls_embedding
