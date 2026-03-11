from typing import *
import os
from transformers import AutoModelForImageSegmentation
import torch
from torchvision import transforms
from PIL import Image


class BiRefNet:
    def __init__(self, model_name: str = "ZhengPeng7/BiRefNet"):
        resolved_model_name = os.environ.get("TRELLIS_BIREFNET_MODEL_PATH", model_name)
        local_files_only = os.path.exists(resolved_model_name)
        self.model = AutoModelForImageSegmentation.from_pretrained(
            resolved_model_name,
            trust_remote_code=True,
            local_files_only=local_files_only,
        )
        self.model.eval()
        self.device = torch.device("cpu")
        self.transform_image = transforms.Compose(
            [
                transforms.Resize((1024, 1024)),
                transforms.ToTensor(),
                transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
            ]
        )
    
    def to(self, device: str):
        self.device = torch.device(device)
        self.model.to(device)

    def cuda(self):
        self.device = torch.device("cuda")
        self.model.cuda()

    def cpu(self):
        self.device = torch.device("cpu")
        self.model.cpu()
        
    def __call__(self, image: Image.Image) -> Image.Image:
        image_size = image.size
        input_images = self.transform_image(image).unsqueeze(0).to(self.device)
        # Prediction
        with torch.no_grad():
            preds = self.model(input_images)[-1].sigmoid().cpu()
        pred = preds[0].squeeze()
        pred_pil = transforms.ToPILImage()(pred)
        mask = pred_pil.resize(image_size)
        image.putalpha(mask)
        return image
    
