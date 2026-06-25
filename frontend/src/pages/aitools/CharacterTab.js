import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Users, Loader2 } from 'lucide-react';
import { CHAR_ROLES, ARC_TYPES } from './constants';

export default function CharacterTab({ state, set, onSubmit, loading }) {
  return (
    <Card className="bg-slate-900/70 border-slate-700">
      <CardHeader>
        <CardTitle className="text-white flex items-center gap-2">
          <Users className="w-5 h-5 text-orange-400" />
          Character Development
        </CardTitle>
        <CardDescription>Create deep, multidimensional character profiles</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-gray-300">Character Name</Label>
              <Input
                value={state.name}
                onChange={(e) => set.name(e.target.value)}
                placeholder="Enter character name"
                className="bg-slate-800 border-slate-600 text-white"
                required
              />
            </div>
            <div>
              <Label className="text-gray-300">Role</Label>
              <Select value={state.role} onValueChange={set.role}>
                <SelectTrigger className="bg-slate-800 border-slate-600 text-white"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {CHAR_ROLES.map((o) => <SelectItem key={o.v} value={o.v}>{o.label}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          </div>
          <div>
            <Label className="text-gray-300">Arc Type</Label>
            <Select value={state.arc} onValueChange={set.arc}>
              <SelectTrigger className="bg-slate-800 border-slate-600 text-white"><SelectValue /></SelectTrigger>
              <SelectContent>
                {ARC_TYPES.map((o) => <SelectItem key={o.v} value={o.v}>{o.label}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-gray-300">Key Traits (comma-separated)</Label>
            <Input
              value={state.traits}
              onChange={(e) => set.traits(e.target.value)}
              placeholder="e.g., stubborn, loyal, secretly insecure"
              className="bg-slate-800 border-slate-600 text-white"
            />
          </div>
          <div>
            <Label className="text-gray-300">Backstory Direction (optional)</Label>
            <Textarea
              value={state.backstory}
              onChange={(e) => set.backstory(e.target.value)}
              placeholder="Any specific backstory elements you want included..."
              className="bg-slate-800 border-slate-600 text-white min-h-[80px]"
            />
          </div>
          <Button type="submit" className="w-full bg-gradient-to-r from-orange-600 to-red-600 hover:from-orange-700 hover:to-red-700" disabled={loading}>
            {loading ? (
              <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Developing...</>
            ) : (
              <><Users className="w-4 h-4 mr-2" /> Develop Character</>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
