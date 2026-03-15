import torch
import numpy as np

class ConfidenceEstimator:
    """Implement uncertainty quantification for multi-label diagnoses."""
    def __init__(self, model, n_mc_samples=10):
        """
        model: The trained ResNet18 model.
        n_mc_samples: Number of forward passes with Dropout enabled (Monte Carlo Dropout).
        """
        self.model = model
        self.n_mc_samples = n_mc_samples

    def estimate(self, image_batch):
        """
        Produce a diagnosis and a confidence (1.0 - uncertainty) score.
        Uses MC Dropout to estimate the predictive distribution variance.
        """
        # Enable Dropout even during 'eval' to get uncertainty
        self.model.train()  # Keep dropout active
        all_samples = []
        
        with torch.no_grad():
            for _ in range(self.n_mc_samples):
                output = self.model(image_batch)
                all_samples.append(output.cpu().numpy())
                
        # Calculate mean prediction and standard deviation
        mean_pred = np.mean(all_samples, axis=0)
        std_pred = np.std(all_samples, axis=0)
        
        # Lower variance/std_pred means HIGHER confidence
        # Final confidence is inverse of normalized standard deviation
        confidence = 1.0 - np.clip(std_pred / (mean_pred + 1e-9), 0, 1.0)
        
        return mean_pred, confidence

def get_clinical_certainty(confidence_vector):
    """
    Summarize class-wise confidence into a single diagnosis certainty score 
    for the UI Dashboard (Layer 7).
    """
    return float(np.mean(confidence_vector))
