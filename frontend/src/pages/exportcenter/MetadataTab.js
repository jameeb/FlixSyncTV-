import React from 'react';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { FileText } from 'lucide-react';

const GENRES = ['drama', 'comedy', 'action', 'thriller', 'horror', 'sci-fi', 'documentary', 'animation'];
const LANGUAGES = ['English', 'Spanish', 'French', 'German', 'Japanese', 'Korean'];
const RATINGS = [
  { v: 'G', label: 'G - General Audiences' },
  { v: 'PG', label: 'PG - Parental Guidance' },
  { v: 'PG-13', label: 'PG-13' },
  { v: 'R', label: 'R - Restricted' },
  { v: 'NC-17', label: 'NC-17' },
];

export default function MetadataTab({ metadata, setMetadata }) {
  const update = (patch) => setMetadata({ ...metadata, ...patch });

  return (
    <div className="space-y-4">
      <h3 className="text-lg font-semibold text-white flex items-center gap-2">
        <FileText className="w-5 h-5 text-emerald-400" />
        Filmhub Metadata (Auto-filled)
      </h3>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <Label className="text-gray-300">Title *</Label>
          <Input
            value={metadata.title}
            onChange={(e) => update({ title: e.target.value })}
            placeholder="Your content title"
            className="bg-slate-800 border-slate-700 text-white"
            required
          />
        </div>
        <div>
          <Label className="text-gray-300">Year *</Label>
          <Input
            type="number"
            value={metadata.year}
            onChange={(e) => update({ year: e.target.value })}
            className="bg-slate-800 border-slate-700 text-white"
            required
          />
        </div>
      </div>

      <div>
        <Label className="text-gray-300">Description *</Label>
        <Textarea
          value={metadata.description}
          onChange={(e) => update({ description: e.target.value })}
          placeholder="Compelling synopsis for distributors..."
          className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
          required
        />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <Label className="text-gray-300">Genre *</Label>
          <Select value={metadata.genre} onValueChange={(v) => update({ genre: v })}>
            <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
              <SelectValue placeholder="Select genre" />
            </SelectTrigger>
            <SelectContent>
              {GENRES.map((g) => (
                <SelectItem key={g} value={g}>{g[0].toUpperCase() + g.slice(1)}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div>
          <Label className="text-gray-300">Language *</Label>
          <Select value={metadata.language} onValueChange={(v) => update({ language: v })}>
            <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {LANGUAGES.map((l) => <SelectItem key={l} value={l}>{l}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div>
        <Label className="text-gray-300">Director(s)</Label>
        <Input
          value={metadata.director}
          onChange={(e) => update({ director: e.target.value })}
          placeholder="John Doe"
          className="bg-slate-800 border-slate-700 text-white"
        />
      </div>

      <div>
        <Label className="text-gray-300">Cast (comma-separated)</Label>
        <Input
          value={metadata.cast}
          onChange={(e) => update({ cast: e.target.value })}
          placeholder="Actor 1, Actor 2, Actor 3"
          className="bg-slate-800 border-slate-700 text-white"
        />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <Label className="text-gray-300">Rating</Label>
          <Select value={metadata.rating} onValueChange={(v) => update({ rating: v })}>
            <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
              <SelectValue placeholder="Select rating" />
            </SelectTrigger>
            <SelectContent>
              {RATINGS.map((r) => <SelectItem key={r.v} value={r.v}>{r.label}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
        <div>
          <Label className="text-gray-300">Runtime (minutes)</Label>
          <Input
            type="number"
            value={metadata.runtime}
            onChange={(e) => update({ runtime: e.target.value })}
            placeholder="90"
            className="bg-slate-800 border-slate-700 text-white"
          />
        </div>
      </div>

      <div>
        <Label className="text-gray-300">Keywords (comma-separated)</Label>
        <Input
          value={metadata.keywords}
          onChange={(e) => update({ keywords: e.target.value })}
          placeholder="keyword1, keyword2, keyword3"
          className="bg-slate-800 border-slate-700 text-white"
        />
      </div>

      <div className="p-4 bg-blue-900/20 border border-blue-800 rounded-lg">
        <p className="text-blue-300 text-sm">
          All metadata fields are auto-filled from your project settings. Edit here to customize for this export.
        </p>
      </div>
    </div>
  );
}
