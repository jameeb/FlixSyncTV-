import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Clapperboard, Loader2, Sparkles } from 'lucide-react';
import { GENRES, FORMATS, TONES } from './constants';

const Opt = ({ items }) => items.map((o) => <SelectItem key={o.v} value={o.v}>{o.label}</SelectItem>);

export default function ScriptTab({ state, set, onSubmit, loading }) {
  return (
    <Card className="bg-slate-900/70 border-slate-700">
      <CardHeader>
        <CardTitle className="text-white flex items-center gap-2">
          <Clapperboard className="w-5 h-5 text-purple-400" />
          Script Generation
        </CardTitle>
        <CardDescription>Generate complete scripts with S.A.C.A.R.R. structure</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <Label className="text-gray-300">Story Concept</Label>
            <Textarea
              value={state.concept}
              onChange={(e) => set.concept(e.target.value)}
              placeholder="Describe your story concept in detail..."
              className="bg-slate-800 border-slate-600 text-white min-h-[100px]"
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-gray-300">Genre</Label>
              <Select value={state.genre} onValueChange={set.genre}>
                <SelectTrigger className="bg-slate-800 border-slate-600 text-white"><SelectValue /></SelectTrigger>
                <SelectContent><Opt items={GENRES} /></SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-gray-300">Format</Label>
              <Select value={state.format} onValueChange={set.format}>
                <SelectTrigger className="bg-slate-800 border-slate-600 text-white"><SelectValue /></SelectTrigger>
                <SelectContent><Opt items={FORMATS} /></SelectContent>
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-gray-300">Number of Scenes</Label>
              <Input
                type="number"
                value={state.scenes}
                onChange={(e) => set.scenes(e.target.value)}
                className="bg-slate-800 border-slate-600 text-white"
                min="1"
                max="20"
              />
            </div>
            <div>
              <Label className="text-gray-300">Tone</Label>
              <Select value={state.tone} onValueChange={set.tone}>
                <SelectTrigger className="bg-slate-800 border-slate-600 text-white"><SelectValue /></SelectTrigger>
                <SelectContent><Opt items={TONES} /></SelectContent>
              </Select>
            </div>
          </div>
          <div>
            <Label className="text-gray-300">Characters (comma-separated)</Label>
            <Input
              value={state.characters}
              onChange={(e) => set.characters(e.target.value)}
              placeholder="e.g., Alex, Jordan, Detective Mills"
              className="bg-slate-800 border-slate-600 text-white"
            />
          </div>
          <Button type="submit" className="w-full bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-700 hover:to-pink-700" disabled={loading}>
            {loading ? (
              <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Generating Script...</>
            ) : (
              <><Sparkles className="w-4 h-4 mr-2" /> Generate Script</>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
