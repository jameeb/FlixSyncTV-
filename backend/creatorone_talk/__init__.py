"""EXPERIMENTAL. Talking for the CreatorOne video model: our own version of two published ideas (JoVA, arXiv 2512.13677). No JoVA code exists or is used.

  mouth   mistakes at the mouth count extra while training
  joint   picture and voice look at each other inside every layer, on one shared clock

Nothing here opens or changes v5a. Not connected to any production path.
"""
from .joint import JointBlock, clock
from .mouth import latent_mask, mouth_box, talk_loss
__all__ = ["JointBlock", "clock", "latent_mask", "mouth_box", "talk_loss"]
