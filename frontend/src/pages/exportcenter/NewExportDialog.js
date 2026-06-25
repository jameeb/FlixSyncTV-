import React, { useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Download, Settings, FileText, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/button';
import FormatQualityTab from './FormatQualityTab';
import MetadataTab from './MetadataTab';
import AdvancedTab from './AdvancedTab';

export default function NewExportDialog({
  open, onOpenChange,
  exportConfig, setExportConfig,
  metadata, setMetadata,
  stylePresets, onSubmit,
}) {
  const [activeTab, setActiveTab] = useState('format');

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

        <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
          <TabsList className="bg-slate-800 border border-slate-700 grid grid-cols-3 mb-6">
            <TabsTrigger value="format" className="data-[state=active]:bg-emerald-600" data-testid="tab-format">
              <Settings className="w-4 h-4 mr-2" />
              Format & Quality
            </TabsTrigger>
            <TabsTrigger value="metadata" className="data-[state=active]:bg-emerald-600" data-testid="tab-metadata">
              <FileText className="w-4 h-4 mr-2" />
              Metadata
            </TabsTrigger>
            <TabsTrigger value="advanced" className="data-[state=active]:bg-emerald-600" data-testid="tab-advanced">
              <Sparkles className="w-4 h-4 mr-2" />
              Advanced
            </TabsTrigger>
          </TabsList>

          <TabsContent value="format" forceMount={activeTab === 'format' ? true : undefined} hidden={activeTab !== 'format'}>
            <FormatQualityTab
              exportConfig={exportConfig}
              setExportConfig={setExportConfig}
              onContinue={() => setActiveTab('metadata')}
            />
          </TabsContent>

          <TabsContent value="metadata" forceMount={activeTab === 'metadata' ? true : undefined} hidden={activeTab !== 'metadata'}>
            <MetadataTab metadata={metadata} setMetadata={setMetadata} />
            <div className="mt-6 flex justify-between">
              <Button
                variant="outline"
                onClick={() => setActiveTab('format')}
                data-testid="back-to-format-btn"
              >
                ← Back to Format
              </Button>
              <Button
                onClick={() => setActiveTab('advanced')}
                className="bg-gradient-to-r from-emerald-600 to-teal-600"
                data-testid="continue-to-advanced-btn"
              >
                Continue to Advanced →
              </Button>
            </div>
          </TabsContent>

          <TabsContent value="advanced" forceMount={activeTab === 'advanced' ? true : undefined} hidden={activeTab !== 'advanced'}>
            <AdvancedTab
              exportConfig={exportConfig}
              setExportConfig={setExportConfig}
              stylePresets={stylePresets}
              onSubmit={onSubmit}
              onBack={() => setActiveTab('metadata')}
            />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}
