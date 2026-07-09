import React from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import {
  Clapperboard, FolderOpen, ScrollText, Wallet, Play, Save, Download, ArrowLeft, Activity, FolderOpen as FolderIcon, LayoutGrid, Server,
} from 'lucide-react';

export default function StudioTopBar({
  projectName, setProjectName,
  onScript, onBudget, onGenerate, onSave, onLoad, onExport, onBack, onDashboard, onNodes, onStatus,
  isLive,
}) {
  return (
    <header className="border-b border-slate-800 bg-slate-950/80 backdrop-blur sticky top-0 z-30">
      <div className="max-w-[1800px] mx-auto px-4 py-2 flex items-center gap-3 flex-wrap">
        {onBack && (
          <Button variant="ghost" size="sm" onClick={onBack} data-testid="studio-back-btn">
            <ArrowLeft className="w-4 h-4 mr-1.5" />
            Back
          </Button>
        )}

        <div className="flex items-center gap-2 pr-3 border-r border-slate-800">
          <Clapperboard className="w-5 h-5 text-cyan-300" />
          <h1 className="text-sm font-black tracking-wide bg-gradient-to-r from-cyan-300 via-white to-fuchsia-300 bg-clip-text text-transparent whitespace-nowrap">
            CREATOR ONE CINEMA STUDIOS
          </h1>
        </div>

        {onDashboard && (
          <Button
            variant="ghost"
            size="sm"
            onClick={onDashboard}
            className="h-7 px-2.5 text-xs hover:bg-slate-800 text-gray-300"
            data-testid="studio-btn-dashboard"
          >
            <LayoutGrid className="w-3.5 h-3.5 mr-1.5" />
            All Tools
          </Button>
        )}

        <div className="flex items-center gap-1.5">
          <FolderOpen className="w-3.5 h-3.5 text-gray-400" />
          <Input
            value={projectName}
            onChange={(e) => setProjectName(e.target.value)}
            className="w-44 bg-slate-900 border-slate-800 text-white text-xs h-7"
            placeholder="Project name"
            data-testid="studio-project-input"
          />
        </div>

        <div className="flex items-center gap-1">
          <ToolbarBtn icon={ScrollText} label="Script" onClick={onScript} testid="studio-btn-script" />
          <ToolbarBtn icon={Wallet} label="Budget" onClick={onBudget} testid="studio-btn-budget" />
          <ToolbarBtn icon={Play} label="Generate" onClick={onGenerate} accent testid="studio-btn-generate" />
          <ToolbarBtn icon={Save} label="Save" onClick={onSave} testid="studio-btn-save" />
          {onLoad && <ToolbarBtn icon={FolderIcon} label="Load" onClick={onLoad} testid="studio-btn-load" />}
          {onNodes && <ToolbarBtn icon={Server} label="Nodes" onClick={onNodes} testid="studio-btn-nodes" />}
          {onStatus && <ToolbarBtn icon={Activity} label="Status" onClick={onStatus} testid="studio-btn-status" />}
          <ToolbarBtn icon={Download} label="Export" onClick={onExport} testid="studio-btn-export" />
        </div>

        <div className="flex-1" />

        {isLive && (
          <Badge className="bg-emerald-500/20 text-emerald-300 border-emerald-500/30 gap-1">
            <Activity className="w-3 h-3" /> Live
          </Badge>
        )}
      </div>
    </header>
  );
}

function ToolbarBtn({ icon: Icon, label, onClick, accent, testid }) {
  return (
    <Button
      variant={accent ? 'default' : 'ghost'}
      size="sm"
      onClick={onClick}
      data-testid={testid}
      className={accent ? 'h-7 px-2.5 text-xs bg-gradient-to-r from-cyan-600 to-fuchsia-600 hover:from-cyan-500 hover:to-fuchsia-500' : 'h-7 px-2.5 text-xs hover:bg-slate-800'}
    >
      <Icon className="w-3.5 h-3.5 mr-1.5" />
      {label}
    </Button>
  );
}
