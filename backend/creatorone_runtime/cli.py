"""Command line: python -m creatorone_runtime.cli <command> ...

  formats                                   list the runtime standards
  plan DIR --title T --format F [--minutes M] [--segments N] [--bible bible.json] [--beats beats.json]
       [--width W --height H --fps F --shot-seconds S]
  generate DIR [--generator command|http|standin] [--changed]
                                            generate every shot that has no take yet (--changed: also shots whose
                                            prompt, characters, references, environment or lighting changed)
  impact DIR                                list shots whose inputs changed since they were made
  dialogue DIR [--fit]                      check every line against its shot; --fit lengthens shots that are too short
  render DIR                                re-make only segments whose shots changed
  qc DIR                                    VideoAgent QC report
  export DIR [--name NAME] [--no-decode]    join all segments (no re-encode) and verify the runtime
  redo DIR SEGMENT [--shots S01-SH003,...]  regenerate one segment (or some shots) and re-render only it
  replace DIR SEGMENT FILE                  use an edited file for one segment
  blender PERFORMANCE.json                  print a Blender script that animates mouths and expressions from an export
  status DIR
"""
import argparse
import json
import sys

from . import generator, performance, pipeline, presets, project, qc, recovery, sound


def main(argv=None):
    ap = argparse.ArgumentParser(prog='creatorone-runtime')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('formats')
    p = sub.add_parser('plan'); p.add_argument('dir'); p.add_argument('--title', required=True)
    p.add_argument('--format', required=True); p.add_argument('--minutes', type=float); p.add_argument('--segments', type=int)
    p.add_argument('--bible'); p.add_argument('--beats'); p.add_argument('--width', type=int, default=1920)
    p.add_argument('--height', type=int, default=1080); p.add_argument('--fps', type=int, default=24)
    p.add_argument('--shot-seconds', type=float, default=10.0)
    for name in ('generate', 'render', 'qc', 'status', 'impact'):
        q = sub.add_parser(name); q.add_argument('dir')
        if name == 'generate':
            q.add_argument('--generator'); q.add_argument('--changed', action='store_true')
    d = sub.add_parser('dialogue'); d.add_argument('dir'); d.add_argument('--fit', action='store_true')
    e = sub.add_parser('export'); e.add_argument('dir'); e.add_argument('--name'); e.add_argument('--no-decode', action='store_true')
    r = sub.add_parser('redo'); r.add_argument('dir'); r.add_argument('segment'); r.add_argument('--shots'); r.add_argument('--generator')
    f = sub.add_parser('replace'); f.add_argument('dir'); f.add_argument('segment'); f.add_argument('file')
    b = sub.add_parser('blender'); b.add_argument('dir')
    a = ap.parse_args(argv)
    if a.cmd == 'blender':
        print(performance.blender_script(a.dir))
        return 0
    if a.cmd == 'formats':
        out = presets.describe()
    elif a.cmd == 'plan':
        pr = project.create(a.dir, a.title, a.format, a.minutes, a.segments,
                            json.load(open(a.bible)) if a.bible else None, json.load(open(a.beats)) if a.beats else None,
                            {'width': a.width, 'height': a.height, 'fps': a.fps}, a.shot_seconds)
        out = pr.summary()
    else:
        pr = project.Project.load(a.dir)
        if a.cmd == 'generate':
            out = pipeline.generate(pr, generator.get_generator(a.generator), include_changed=a.changed)
        elif a.cmd == 'dialogue':
            out = {'fit': sound.fit(pr)} if a.fit else {}
            if a.fit:
                pr.save()
            out.update(sound.check(pr))
        elif a.cmd == 'impact':
            out = recovery.changed_shots(pr)
        elif a.cmd == 'render':
            out = pipeline.render_all(pr)
        elif a.cmd == 'qc':
            out = qc.run(pr)
        elif a.cmd == 'export':
            out = pipeline.export(pr, a.name, not a.no_decode)
        elif a.cmd == 'redo':
            out = pipeline.regenerate_segment(pr, generator.get_generator(a.generator), a.segment,
                                              a.shots.split(',') if a.shots else None)
        elif a.cmd == 'replace':
            out = pipeline.replace_segment_file(pr, a.segment, a.file)
        else:
            out = pr.summary()
    json.dump(out, sys.stdout, indent=1, default=str)
    print()
    return 0 if not (isinstance(out, dict) and out.get('status') == 'FAIL') else 1


if __name__ == '__main__':
    sys.exit(main())
