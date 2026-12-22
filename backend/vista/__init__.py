"""C1 VISTA: CreatorOne's one video agent. Experimental, on its own branch, connected to nothing in the live site.

    from vista import Vista
    v = Vista("productions/my_film"); v.plan(script_text, references={...}); v.produce(); v.ask("when does DANIEL hold the tablet?")

What it is made of (docs/vista/MIGRATION_PLAN.md):
  understanding/  reads footage: cuts, words for each two seconds, people followed and recognised again   (was videoagent_cpu)
  planning        script -> shots, in the script's own words                                              (uses ecosystem.story)
  production      makes, joins, resumes and exports long films                                            (is creatorone_runtime, the Long Video Agent)
  reasoning       asks several models the same question, compares them, decides                           (method from Big-AGI's Beam)
  judges          the models it asks about a take, MAGNUS among them
  engines         picks which video model makes a shot, and which one tries next
  memory          one database per production: every take, person, judgement and correction, kept between runs
"""
from .agent import Vista  # noqa: F401

__version__ = "0.1.0"
