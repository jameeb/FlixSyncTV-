"""How VISTA learns. One brain, one memory, one agent.

  store     the private record: measurements, reviews, lessons, corrections and training runs. Never pictures, never inside a code repository
  measures  what is read from a clip: movement, camera, light, detail. The same reading for real and made footage
  corpus    brings footage in, and puts known faults into real clips so VISTA can be examined on mistakes whose name is certain
  mind      the one trained network: seeing, judging and directing are read from the same understanding
  improver  the director's words -> lessons; before and after -> which corrections worked
  whole     what the agent (vista.Vista) can do with them: learn, understand a request, direct, watch itself, correct itself, remember

It is separate from the video model's training. Nothing here opens, trains or writes a video model's weights; they are only fingerprinted.
"""
