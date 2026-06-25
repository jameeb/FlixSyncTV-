import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Film, Loader2, Eye } from 'lucide-react';
import { DETAIL_LEVELS } from './constants';

export default function SceneTab({ state, set, onSubmit, loading }) {
  return (
    <Card className="bg-slate-900/70 border-slate-700">
      <CardHeader>
        <CardTitle className="text-white flex items-center gap-2">
          <Film className="w-5 h-5 text-blue-400" />
          Scene Breakdown
        </CardTitle>
        <CardDescription>Analyze and breakdown your script scene-by-scene</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <Label className="text-gray-300">Script Text</Label>
            <Textarea
              value={state.script}
              onChange={(e) => set.script(e.target.value)}
              placeholder="Paste your script here for scene-by-scene analysis..."
              className="bg-slate-800 border-slate-600 text-white min-h-[200px]"
              required
            />
          </div>
          <div>
            <Label className="text-gray-300">Detail Level</Label>
            <Select value={state.detail} onValueChange={set.detail}>
              <SelectTrigger className="bg-slate-800 border-slate-600 text-white"><SelectValue /></SelectTrigger>
              <SelectContent>
                {DETAIL_LEVELS.map((o) => <SelectItem key={o.v} value={o.v}>{o.label}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <Button type="submit" className="w-full bg-gradient-to-r from-blue-600 to-cyan-600 hover:from-blue-700 hover:to-cyan-700" disabled={loading}>
            {loading ? (
              <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Analyzing...</>
            ) : (
              <><Eye className="w-4 h-4 mr-2" /> Breakdown Scenes</>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
