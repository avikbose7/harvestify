from __future__ import annotations

import base64
from io import BytesIO
from typing import Any

import numpy as np
from PIL import Image


def generate_gradcam_data_url(
    tf: Any,
    model: Any,
    image: Image.Image,
    model_input: np.ndarray,
    class_index: int,
    alpha: float = 0.42,
) -> str:
    conv_layer = find_last_conv_layer(model)
    if conv_layer is None:
        return ""

    grad_model = tf.keras.Model(model.inputs, [conv_layer.output, model.output])
    input_tensor = tf.convert_to_tensor(np.expand_dims(model_input, 0), dtype=tf.float32)
    with tf.GradientTape() as tape:
        conv_outputs, predictions = grad_model(input_tensor, training=False)
        loss = predictions[:, class_index]
    gradients = tape.gradient(loss, conv_outputs)
    if gradients is None:
        return ""

    pooled_gradients = tf.reduce_mean(gradients, axis=(0, 1, 2))
    heatmap = tf.reduce_sum(tf.multiply(pooled_gradients, conv_outputs[0]), axis=-1)
    heatmap = tf.maximum(heatmap, 0)
    max_value = tf.reduce_max(heatmap)
    if float(max_value.numpy()) <= 0:
        return ""
    heatmap = (heatmap / max_value).numpy()
    return overlay_heatmap(image, heatmap, alpha)


def find_last_conv_layer(model: Any) -> Any | None:
    for layer in reversed(model.layers):
        class_name = layer.__class__.__name__.lower()
        if "conv" in class_name and len(getattr(layer, "output_shape", [])) != 0:
            return layer
        if hasattr(layer, "layers"):
            nested = find_last_conv_layer(layer)
            if nested is not None:
                return nested
    return None


def overlay_heatmap(image: Image.Image, heatmap: np.ndarray, alpha: float) -> str:
    base = image.convert("RGB").resize((224, 224))
    heatmap_image = Image.fromarray(np.uint8(255 * heatmap)).resize(base.size)
    heatmap_array = np.asarray(heatmap_image, dtype=np.float32) / 255.0
    color = np.zeros((base.height, base.width, 3), dtype=np.float32)
    color[..., 0] = np.clip(1.7 * heatmap_array, 0, 1)
    color[..., 1] = np.clip(1.7 * (1.0 - np.abs(heatmap_array - 0.55) * 2.0), 0, 1)
    color[..., 2] = np.clip(1.2 * (1.0 - heatmap_array), 0, 1)
    base_array = np.asarray(base, dtype=np.float32) / 255.0
    blended = np.clip((1.0 - alpha) * base_array + alpha * color, 0, 1)
    output = Image.fromarray(np.uint8(blended * 255))
    buffer = BytesIO()
    output.save(buffer, format="JPEG", quality=90)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"
