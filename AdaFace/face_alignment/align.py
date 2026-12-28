import sys
import os

from . import mtcnn
import argparse
from PIL import Image
from tqdm import tqdm
import random
from datetime import datetime
mtcnn_model = mtcnn.MTCNN(device='cpu', crop_size=(112, 112))

def add_padding(pil_img, top, right, bottom, left, color=(0,0,0)):
    width, height = pil_img.size
    new_width = width + right + left
    new_height = height + top + bottom
    result = Image.new(pil_img.mode, (new_width, new_height), color)
    result.paste(pil_img, (left, top))
    return result


def get_aligned_face(image_path, rgb_pil_image=None):
    """Return the first aligned face, or None if no face is found."""

    img = None

    try:
        if rgb_pil_image is None:
            img = Image.open(image_path).convert("RGB")
        else:
            if not isinstance(rgb_pil_image, Image.Image):
                raise TypeError(
                    "Expected a PIL image or an image path."
                )
            img = rgb_pil_image.convert("RGB")

        bboxes, faces = mtcnn_model.align_multi(img, limit=1)

        if faces is None or len(faces) == 0:
            print("[DEBUG] MTCNN found no face in this image.")
            return None

        face = faces[0]

        if face is None:
            return None

        return face

    except Exception as e:
        print("[DEBUG] Face alignment failed:", repr(e))
        return None

    finally:
        if rgb_pil_image is None and img is not None:
            img.close()


