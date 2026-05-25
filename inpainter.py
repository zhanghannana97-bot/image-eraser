import os
import torch
import numpy as np
from PIL import Image


class LaMaInpainter:
    def __init__(self):
        self.device = "cpu"
        print(f"Loading LaMa model on {self.device}...")

        # Download model if needed
        from simple_lama_inpainting.utils import download_model
        LAMA_MODEL_URL = "https://github.com/enesmsahin/simple-lama-inpainting/releases/download/v0.1.0/big-lama.pt"
        model_path = download_model(LAMA_MODEL_URL)

        # Force CPU loading via buffer trick
        self.model = torch.jit.load(model_path, map_location="cpu")
        self.model.eval()

        print("Model loaded.")

    def inpaint(self, image: Image.Image, mask: Image.Image) -> Image.Image:
        if image.mode != "RGB":
            image = image.convert("RGB")
        if mask.mode != "L":
            mask = mask.convert("L")

        mask_array = np.array(mask)
        if mask_array.max() <= 1:
            mask_array = mask_array * 255
            mask = Image.fromarray(mask_array.astype(np.uint8))

        from simple_lama_inpainting.utils import prepare_img_and_mask
        img_tensor, mask_tensor = prepare_img_and_mask(image, mask, self.device)

        with torch.no_grad():
            result = self.model(img_tensor, mask_tensor)

        result = result[0].permute(1, 2, 0).detach().cpu().numpy()
        result = (result * 255).clip(0, 255).astype(np.uint8)
        return Image.fromarray(result, mode="RGB")
