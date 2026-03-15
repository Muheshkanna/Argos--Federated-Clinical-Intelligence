import torch
import torch.nn as nn

class VitalsLSTM(nn.Module):
    def __init__(self, input_size=6, hidden_size=128, num_layers=2, num_classes=14):
        super().__init__()
        """
        input_size: 6 vital features per timestep
        hidden_size: 128 LSTM units
        num_layers: 2 stacked LSTM layers
        """
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,   # input shape: (batch, time_steps, features)
            dropout=0.2,
            bidirectional=False
        )
        self.classifier = nn.Sequential(
            nn.Linear(hidden_size, 64),
            nn.ReLU(),
            nn.Linear(64, num_classes)
        )

    def forward(self, x):
        """x shape: (batch, time_steps=24, features=6)"""
        lstm_out, (hidden, cell) = self.lstm(x)
        # Use the last timestep's hidden state
        last_hidden = lstm_out[:, -1, :]          # (batch, 128)
        logits = self.classifier(last_hidden)      # (batch, 14)
        return logits, last_hidden
