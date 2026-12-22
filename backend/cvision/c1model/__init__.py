"""CreatorOne C1 image model: CreatorOne's own image-generation model, trained from scratch.

Every weight in this model is trained by CreatorOne from random initialisation. No pretrained image-generation,
image-encoder or text-encoder weights from anyone else are loaded, at training or at inference.

Parts (all ours):
  autoencoder.py  C1-AE: compresses 128x128 images to 16x16x4 latents and back
  text.py         C1-Text: tokenizer built from our captions + a small transformer text encoder
  unet.py         C1-UNet: the latent denoiser, conditioned on text, style and optional reference images
  diffusion.py    v-prediction diffusion: training loss, DDIM sampling, image-to-image, inpainting, references
  data.py         dataset shards with a licence for every image (see build_dataset_aic.py)
  train_ae.py, train_unet.py, evaluate.py, registry.py, server.py (the inference service CVision talks to)

Libraries used as tools: PyTorch, NumPy, Pillow.
"""
