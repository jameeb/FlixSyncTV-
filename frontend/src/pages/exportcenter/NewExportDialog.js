import React from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Download, Settings, FileText, Sparkles } from 'lucide-react';
import FormatQualityTab from './FormatQualityTab';
import MetadataTab from './MetadataTab';
import AdvancedTab from './AdvancedTab';

export default function NewExportDialog({
  open, onOpenChange,
  exportConfig, setExportConfig,
  metadata, setMetadata,
  stylePresets, onSubmit,
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="bg-slate-900 border-slate-700 max-w-4xl max-h-[90vh] overflow-y-auto"
        data-testid="new-export-modal"
      >
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold text-white flex items-center gap-2">
            <Download className="w-6 h-6 text-emerald-400" />
            Create Filmhub-Ready Export
          </DialogTitle>
        </DialogHeader>

        <Tabs defaultValue="format" className="w-full">
          <TabsList className="bg-slate-800 border border-slate-700 grid grid-cols-3 mb-6">
            <TabsTrigger value="format" className="data-[state=active]:bg-emerald-600">
              <Settings className="w-4 h-4 mr-2" />
              Format & Quality
            </TabsTrigger>
            <TabsTrigger value="metadata" className="data-[state=active]:bg-emerald-600">
              <FileText className="w-4 h-4 mr-2" />
              Metadata
            </TabsTrigger>
            <TabsTrigger value="advanced" className="data-[state=active]:bg-emerald-600">
              <Sparkles className="w-4 h-4 mr-2" />
              Advanced
            </TabsTrigger>
          </TabsList>

          <TabsContent value="format">
            <FormatQualityTab
              exportConfig={exportConfig}
              setExportConfig={setExportConfig}
              onSubmit={onSubmit}
            />
          </TabsContent>

          <TabsContent value="metadata">
            <MetadataTab metadata={metadata} setMetadata={setMetadata} />
          </TabsContent>

          <TabsContent value="advanced">
            <AdvancedTab
              exportConfig={exportConfig}
              setExportConfig={setExportConfig}
              stylePresets={stylePresets}
              onSubmit={onSubmit}
            />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}
