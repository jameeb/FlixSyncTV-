import { Zap, Target, Eye, Heart, Lightbulb, CheckCircle2 } from 'lucide-react';

// S.A.C.A.R.R. Framework Stages
export const SACARR_STAGES = [
  { id: 'stimulation',  name: 'Stimulation',  icon: Zap,           color: 'text-yellow-400', bgColor: 'bg-yellow-500/20', description: 'Immediate hook that grabs attention',  tips: 'Start with conflict, mystery, or striking visuals' },
  { id: 'anticipation', name: 'Anticipation', icon: Target,        color: 'text-blue-400',   bgColor: 'bg-blue-500/20',   description: 'Build suspense and motivation',         tips: 'Create questions, stakes, and forward momentum' },
  { id: 'captivation',  name: 'Captivation',  icon: Eye,           color: 'text-purple-400', bgColor: 'bg-purple-500/20', description: 'Maintain narrative traction',           tips: 'Develop characters, escalate tension, reveal layers' },
  { id: 'affection',    name: 'Affection',    icon: Heart,         color: 'text-red-400',    bgColor: 'bg-red-500/20',    description: 'Create emotional bonds',                tips: 'Show vulnerability, relatable struggles, empathy' },
  { id: 'revelation',   name: 'Revelation',   icon: Lightbulb,     color: 'text-orange-400', bgColor: 'bg-orange-500/20', description: 'Deliver twists and evolution',          tips: 'Surprise but satisfy, transform characters' },
  { id: 'retention',    name: 'Retention',    icon: CheckCircle2,  color: 'text-green-400',  bgColor: 'bg-green-500/20',  description: 'Memorable, lasting impact',             tips: 'Satisfying resolution, lingering emotions, call-back' },
];

export const GENRES = [
  { v: 'drama', label: 'Drama' }, { v: 'comedy', label: 'Comedy' },
  { v: 'thriller', label: 'Thriller' }, { v: 'horror', label: 'Horror' },
  { v: 'sci-fi', label: 'Sci-Fi' }, { v: 'romance', label: 'Romance' },
  { v: 'action', label: 'Action' },
];

export const FORMATS = [
  { v: 'micro_series', label: 'Micro Series (<20 min)' },
  { v: 'short',        label: 'Short (20–30 min)' },
  { v: 'feature',      label: 'Feature (1+ hour)' },
];

export const TONES = [
  { v: 'dramatic', label: 'Dramatic' }, { v: 'lighthearted', label: 'Lighthearted' },
  { v: 'dark', label: 'Dark' }, { v: 'uplifting', label: 'Uplifting' },
  { v: 'suspenseful', label: 'Suspenseful' },
];

export const EMOTIONS = [
  { v: 'neutral', label: 'Neutral' }, { v: 'tense', label: 'Tense' },
  { v: 'romantic', label: 'Romantic' }, { v: 'angry', label: 'Angry' },
  { v: 'sad', label: 'Sad' }, { v: 'joyful', label: 'Joyful' },
  { v: 'fearful', label: 'Fearful' },
];

export const DETAIL_LEVELS = [
  { v: 'basic', label: 'Basic' }, { v: 'detailed', label: 'Detailed' },
  { v: 'comprehensive', label: 'Comprehensive' },
];

export const CHAR_ROLES = [
  { v: 'protagonist', label: 'Protagonist' }, { v: 'antagonist', label: 'Antagonist' },
  { v: 'supporting', label: 'Supporting' }, { v: 'mentor', label: 'Mentor' },
  { v: 'love_interest', label: 'Love Interest' },
];

export const ARC_TYPES = [
  { v: 'transformation', label: 'Transformation (change who they are)' },
  { v: 'growth',         label: 'Growth (become better version)' },
  { v: 'fall',           label: 'Fall (tragic decline)' },
  { v: 'redemption',     label: 'Redemption (overcome past)' },
  { v: 'steadfast',      label: 'Steadfast (change the world around them)' },
];
