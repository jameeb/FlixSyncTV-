import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Brain, Loader2 } from 'lucide-react';
import { GENRES } from './constants';

export default function PlotTab({ state, set, onSubmit, loading }) {
  return (
    <Card className="bg-slate-900/70 border-slate-700">
      <CardHeader>
        <CardTitle className="text-white flex items-center gap-2">
          <Brain className="w-5 h-5 text-pink-400" />
          Plot Analysis
        </CardTitle>
        <CardDescription>Analyze your plot structure and get S.A.C.A.R.R. scores</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <Label className="text-gray-300">Plot Summary</Label>
            <Textarea
              value={state.summary}
              onChange={(e) => set.summary(e.target.value)}
              placeholder="Describe your complete plot from beginning to end..."
              className="bg-slate-800 border-slate-600 text-white min-h-[200px]"
              required
            />
          </div>
          <div>
            <Label className="text-gray-300">Genre</Label>
            <Select value={state.genre} onValueChange={set.genre}>
              <SelectTrigger className="bg-slate-800 border-slate-600 text-white"><SelectValue /></SelectTrigger>
              <SelectContent>
                {GENRES.map((o) => <SelectItem key={o.v} value={o.v}>{o.label}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <Button type="submit" className="w-full bg-gradient-to-r from-pink-600 to-purple-600 hover:from-pink-700 hover:to-purple-700" disabled={loading}>
            {loading ? (
              <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Analyzing...</>
            ) : (
              <><Brain className="w-4 h-4 mr-2" /> Analyze Plot</>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
