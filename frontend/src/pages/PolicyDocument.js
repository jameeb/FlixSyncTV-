import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ArrowLeft, Shield, Eye, Lock, Globe, DollarSign, FileText } from 'lucide-react';

const PolicyDocument = () => {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-gray-900 text-white">
      <div className="max-w-4xl mx-auto p-8">
        {/* Header */}
        <Button
          onClick={() => navigate(-1)}
          variant="ghost"
          className="mb-6"
        >
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back
        </Button>

        <div className="bg-gradient-to-r from-blue-900 to-purple-900 p-8 rounded-lg mb-8">
          <h1 className="text-4xl font-bold mb-2">📜 FLIXSYNCTV — OFFICIAL PLATFORM POLICY</h1>
          <p className="text-xl text-gray-300">
            AI Testing, Upload Compliance, Licensing, Engagement & Visibility Rules
          </p>
          <p className="text-sm text-gray-400 mt-2">Policy Code: FS-AICCS-12.9</p>
          <p className="text-sm text-gray-400">
            Issued by: FlixSyncTV — AI Governance & Content Standards Division
          </p>
        </div>

        {/* Purpose */}
        <section className="mb-8 bg-gray-800 p-6 rounded-lg">
          <h2 className="text-2xl font-bold mb-4 flex items-center gap-2">
            <FileText className="w-6 h-6 text-blue-400" />
            1. PURPOSE
          </h2>
          <p className="text-gray-300 mb-4">
            This policy establishes mandatory rules for:
          </p>
          <ul className="list-disc list-inside space-y-2 text-gray-300 ml-4">
            <li>AI-assisted upload testing</li>
            <li>Platform compliance screening</li>
            <li>Content visibility modes (Private/Public)</li>
            <li>Licensing and ownership</li>
            <li>Adult content restrictions</li>
            <li>Monetization eligibility</li>
          </ul>
          <p className="text-gray-300 mt-4">
            <strong>The goal is to protect:</strong>
          </p>
          <ul className="list-disc list-inside space-y-2 text-gray-300 ml-4">
            <li>Platform legal integrity</li>
            <li>User safety & privacy</li>
            <li>Creator monetization rights</li>
            <li>High viewer engagement</li>
          </ul>
        </section>

        {/* Private vs Public */}
        <section className="mb-8 bg-gray-800 p-6 rounded-lg">
          <h2 className="text-2xl font-bold mb-4 flex items-center gap-2">
            <Eye className="w-6 h-6 text-purple-400" />
            6. PRIVATE vs PUBLIC MODE RULES
          </h2>
          
          <div className="grid md:grid-cols-2 gap-4">
            <div className="bg-gray-700 p-4 rounded-lg border-2 border-gray-600">
              <h3 className="font-bold text-lg mb-3 flex items-center gap-2">
                <Lock className="w-5 h-5 text-gray-400" />
                🔒 PRIVATE MODE
              </h3>
              <ul className="list-disc list-inside space-y-2 text-gray-300 text-sm">
                <li>Content visible only to uploader</li>
                <li>Functions as personal streaming vault</li>
                <li>Can store unlicensed or incomplete material</li>
                <li>AI moderation not required</li>
                <li>User may edit, review, or test freely</li>
                <li className="text-red-400 font-semibold">No monetization</li>
              </ul>
            </div>

            <div className="bg-blue-900/30 p-4 rounded-lg border-2 border-blue-500">
              <h3 className="font-bold text-lg mb-3 flex items-center gap-2">
                <Globe className="w-5 h-5 text-blue-400" />
                🌐 PUBLIC MODE
              </h3>
              <ul className="list-disc list-inside space-y-2 text-gray-300 text-sm">
                <li>Only legal, licensed, compliant streams</li>
                <li>AI moderation required</li>
                <li>S.A.C.A.R.R. compliance required</li>
                <li>Licensing Proof required</li>
                <li className="text-green-400 font-semibold">Monetization eligibility possible</li>
                <li>Visible to all users</li>
              </ul>
            </div>
          </div>
        </section>

        {/* S.A.C.A.R.R Framework */}
        <section className="mb-8 bg-gray-800 p-6 rounded-lg">
          <h2 className="text-2xl font-bold mb-4 flex items-center gap-2">
            <Shield className="w-6 h-6 text-green-400" />
            5. CONTENT STRUCTURE (S.A.C.A.R.R. COMPLIANCE)
          </h2>
          <p className="text-gray-300 mb-4">
            Public uploads (including adult) must pass the 6-stage engagement principles:
          </p>
          <div className="space-y-3">
            <div className="bg-gray-700 p-3 rounded">
              <strong className="text-blue-400">Stimulation</strong> — immediate hook
            </div>
            <div className="bg-gray-700 p-3 rounded">
              <strong className="text-purple-400">Anticipation</strong> — suspense & motivation
            </div>
            <div className="bg-gray-700 p-3 rounded">
              <strong className="text-pink-400">Captivation</strong> — narrative traction
            </div>
            <div className="bg-gray-700 p-3 rounded">
              <strong className="text-red-400">Affection</strong> — emotional bond
            </div>
            <div className="bg-gray-700 p-3 rounded">
              <strong className="text-orange-400">Revelation</strong> — twist/evolution
            </div>
            <div className="bg-gray-700 p-3 rounded">
              <strong className="text-yellow-400">Resolution</strong> — logical payoff
            </div>
          </div>
          <p className="text-sm text-gray-400 mt-4">
            AI agents evaluate S.A.C.A.R.R compliance before approving Public Mode.
            <strong className="text-green-400"> Minimum average score: 6.0/10</strong>
          </p>
        </section>

        {/* Prohibited Content */}
        <section className="mb-8 bg-gray-800 p-6 rounded-lg">
          <h2 className="text-2xl font-bold mb-4 flex items-center gap-2 text-red-400">
            ⛔ 4. CONTENT COMPLIANCE RULES
          </h2>
          <h3 className="font-bold mb-3">4.1 Explicit Prohibitions</h3>
          <p className="text-gray-300 mb-3">
            Whether Private or Public, content may <strong className="text-red-400">never</strong> include:
          </p>
          <div className="grid md:grid-cols-2 gap-2">
            <div className="bg-red-900/30 p-3 rounded border border-red-500">
              ❌ Graphic gore
            </div>
            <div className="bg-red-900/30 p-3 rounded border border-red-500">
              ❌ Torture
            </div>
            <div className="bg-red-900/30 p-3 rounded border border-red-500">
              ❌ Real-world illegal acts
            </div>
            <div className="bg-red-900/30 p-3 rounded border border-red-500">
              ❌ Copyright piracy
            </div>
            <div className="bg-red-900/30 p-3 rounded border border-red-500">
              ❌ Identity-based hate speech
            </div>
            <div className="bg-red-900/30 p-3 rounded border border-red-500">
              ❌ Political extremism
            </div>
          </div>
        </section>

        {/* Monetization */}
        <section className="mb-8 bg-gray-800 p-6 rounded-lg">
          <h2 className="text-2xl font-bold mb-4 flex items-center gap-2">
            <DollarSign className="w-6 h-6 text-green-400" />
            9. MONETIZATION RULES
          </h2>
          <p className="text-gray-300 mb-3">
            Only <strong className="text-green-400">Public Mode</strong> content can earn revenue.
          </p>
          <p className="text-gray-300 mb-3">Monetization eligibility requires:</p>
          <ul className="list-disc list-inside space-y-2 text-gray-300 ml-4">
            <li>Licensed or owned content</li>
            <li>Compliance with platform rules</li>
            <li>No hate speech</li>
            <li>No illegal or violent content</li>
            <li>No propaganda</li>
            <li>S.A.C.A.R.R.-aligned storytelling structure</li>
          </ul>
          <div className="bg-red-900/30 border border-red-500 p-4 rounded mt-4">
            <p className="text-red-300">
              <strong>Private Mode content:</strong>
            </p>
            <ul className="list-disc list-inside text-red-300 ml-4">
              <li>Never monetized</li>
              <li>Never algorithmically promoted</li>
            </ul>
          </div>
        </section>

        {/* Public Release Workflow */}
        <section className="mb-8 bg-gray-800 p-6 rounded-lg">
          <h2 className="text-2xl font-bold mb-4">8. PUBLIC RELEASE WORKFLOW</h2>
          <div className="space-y-3">
            <div className="flex items-center gap-3">
              <div className="bg-blue-600 text-white w-8 h-8 rounded-full flex items-center justify-center font-bold">
                1
              </div>
              <p className="text-gray-300">Creator requests Public Mode</p>
            </div>
            <div className="flex items-center gap-3">
              <div className="bg-blue-600 text-white w-8 h-8 rounded-full flex items-center justify-center font-bold">
                2
              </div>
              <p className="text-gray-300">AI runs full compliance screening</p>
            </div>
            <div className="flex items-center gap-3">
              <div className="bg-blue-600 text-white w-8 h-8 rounded-full flex items-center justify-center font-bold">
                3
              </div>
              <p className="text-gray-300">AI checks licensing metadata</p>
            </div>
            <div className="flex items-center gap-3">
              <div className="bg-green-600 text-white w-8 h-8 rounded-full flex items-center justify-center font-bold">
                ✓
              </div>
              <p className="text-gray-300">If compliant → <strong className="text-green-400">Approved</strong></p>
            </div>
            <div className="flex items-center gap-3">
              <div className="bg-red-600 text-white w-8 h-8 rounded-full flex items-center justify-center font-bold">
                ✗
              </div>
              <p className="text-gray-300">If not → <strong className="text-red-400">Rejected</strong>, remains Private Mode</p>
            </div>
          </div>
        </section>

        {/* Footer */}
        <div className="bg-gray-800 p-6 rounded-lg text-center">
          <p className="text-gray-400 mb-4">
            Policy Version: <strong className="text-white">FS-AICCS-12.9</strong>
          </p>
          <p className="text-sm text-gray-500">
            For questions or concerns, contact FlixSyncTV AI Governance & Content Standards Division
          </p>
        </div>
      </div>
    </div>
  );
};

export default PolicyDocument;
