import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { MessageSquare, Loader2 } from 'lucide-react';
import { EMOTIONS } from './constants';

export default function DialogueTab({ state, set, onSubmit, loading }) {
  return (
    <Card className="bg-slate-900/70 border-slate-700">
      <CardHeader>
        <CardTitle className="text-white flex items-center gap-2">
          <MessageSquare className="w-5 h-5 text-green-400" />
          Dialogue Suggestions
        </CardTitle>
        <CardDescription>Generate authentic dialogue options for your scenes</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <Label className="text-gray-300">Scene Context</Label>
            <Textarea
              value={state.context}
              onChange={(e) => set.context(e.target.value)}
              placeholder="Describe the scene situation, setting, and what needs to happen..."
              className="bg-slate-800 border-slate-600 text-white min-h-[100px]"
              required
            />
          </div>
          <div>
            <Label className="text-gray-300">Characters (comma-separated)</Label>
            <Input
              value={state.characters}
              onChange={(e) => set.characters(e.target.value)}
              placeholder="e.g., Sarah, Michael"
              className="bg-slate-800 border-slate-600 text-white"
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-gray-300">Emotion</Label>
              <Select value={state.emotion} onValueChange={set.emotion}>
                <SelectTrigger className="bg-slate-800 border-slate-600 text-white"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {EMOTIONS.map((o) => <SelectItem key={o.v} value={o.v}>{o.label}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-gray-300">Subtext (optional)</Label>
              <Input
                value={state.subtext}
                onChange={(e) => set.subtext(e.target.value)}
                placeholder="What's unsaid between the lines"
                className="bg-slate-800 border-slate-600 text-white"
              />
            </div>
          </div>
          <Button type="submit" className="w-full bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700" disabled={loading}>
            {loading ? (
              <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Generating...</>
            ) : (
              <><MessageSquare className="w-4 h-4 mr-2" /> Generate Dialogue</>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
