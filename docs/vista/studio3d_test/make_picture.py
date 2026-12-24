"""Makes one test picture with SDXL-Turbo on a 16 GB CPU machine: python make_picture.py "<words>" <seed> <out.jpg>
Full 32-bit numbers (half precision runs very slowly on many CPUs), and the two text readers are let go before the picture is drawn, so it all fits."""
import gc, sys
import cv2, numpy as np, torch
if not hasattr(torch.jit, 'script'): torch.jit.script = lambda f=None, *a, **k: f      # this torch dropped torch.jit.script; the picture maker still names it
from diffusers import StableDiffusionXLPipeline
words, seed, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]; M = 'stabilityai/sdxl-turbo'
p = StableDiffusionXLPipeline.from_pretrained(M, variant='fp16', torch_dtype=torch.float32, unet=None, vae=None, low_cpu_mem_usage=True)
with torch.no_grad(): pe, _, pp, _ = p.encode_prompt(words, do_classifier_free_guidance=False)
del p; gc.collect()
p = StableDiffusionXLPipeline.from_pretrained(M, variant='fp16', torch_dtype=torch.float32, text_encoder=None, text_encoder_2=None, tokenizer=None, tokenizer_2=None, low_cpu_mem_usage=True); p.vae.enable_tiling()
im = np.array(p(prompt_embeds=pe, pooled_prompt_embeds=pp, num_inference_steps=4, guidance_scale=0.0, width=1344, height=768, generator=torch.Generator().manual_seed(seed)).images[0])
cv2.imwrite(out, cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
