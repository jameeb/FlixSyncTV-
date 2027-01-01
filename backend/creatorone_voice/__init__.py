"""CreatorOne Voice Studio: the character voice library, kept separate from the engines that speak.

  gallery.py   voice catalogues (e.g. VoiceStudio Gallery's manifest.json): import, validate, search, keep each item's author,
               source and licence; recorded voices are only imported with an accepted licence and a checked SHA-256
  library.py   a project's voices: reusable recipes, character profiles, casting into the film bible (voice_ref / voice_spec),
               retrieval by character for every scene of a production
  engines.py   the engines that speak (modular): UniThroat (CPU, offline), any local command; an engine says what it can do
VISTA casts through library.cast() and asks library.voice_for(character) for each line."""
from .gallery import Gallery, GalleryError  # noqa: F401
from .library import VoiceLibrary  # noqa: F401
