import torch
import numpy as np
import shap
from pytorch_grad_cam import GradCAM
from pytorch_grad_cam.utils.image import show_cam_on_image

def get_gradcam_heatmap(model, image_tensor, target_class_idx):
    """
    Generates a GradCAM heatmap for a specific predicted class.
    
    Returns: numpy array (224, 224) with heatmap values 0-1
    The heatmap shows WHICH regions of the X-ray drove the prediction.
    """
    # Target the last conv layer of ResNet18 — 'layer4'
    target_layers = [model.cnn.backbone.layer4[-1]]

    cam = GradCAM(model=model.cnn, target_layers=target_layers)
    targets = [lambda output: output[0, target_class_idx]]

    grayscale_cam = cam(input_tensor=image_tensor, targets=targets)
    return grayscale_cam[0]   # (224, 224)

def get_shap_values(model, background_data, patient_data):
    """
    Returns SHAP values for tabular vitals/lab features.
    
    SHAP tells you: feature X pushed prediction UP by +0.34, feature Y DOWN by -0.12
    This is what appears in the physician's diagnostic card.
    """
    # DeepExplainer works with PyTorch models
    explainer = shap.DeepExplainer(model.lstm, background_data)
    shap_values = explainer.shap_values(patient_data)

    # Returns: list of 14 arrays (one per class), each shape (n_samples, time_steps, features)
    # Average over time dimension for a per-feature summary
    summary = [sv.mean(axis=1) for sv in shap_values]
    return summary
