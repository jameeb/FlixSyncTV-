import React from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ArrowLeft } from 'lucide-react';
import SubtitleEditor from '@/components/SubtitleEditor';

const SubtitleEditorPage = () => {
  const { api } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-gray-900 p-8">
      <div className="max-w-6xl mx-auto">
        <Button
          onClick={() => navigate('/creator/easyedit')}
          variant="ghost"
          className="mb-6 text-white"
        >
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to EasyEdit
        </Button>

        <SubtitleEditor api={api} />
      </div>
    </div>
  );
};

export default SubtitleEditorPage;
