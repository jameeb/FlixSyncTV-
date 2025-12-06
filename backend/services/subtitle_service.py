"""
Subtitle Service
Handles subtitle editing, syncing, translation, and format conversion
"""

import re
import logging
from typing import List, Dict, Optional
from datetime import timedelta
import os

logger = logging.getLogger(__name__)


class SubtitleService:
    """Service for subtitle operations"""
    
    SUPPORTED_FORMATS = ['srt', 'vtt', 'ssa', 'ass']
    
    def __init__(self):
        logger.info("Subtitle Service initialized")
    
    def parse_srt(self, content: str) -> List[Dict]:
        """
        Parse SRT subtitle format
        
        Returns list of subtitle entries:
        [{"index": 1, "start": "00:00:01,000", "end": "00:00:03,000", "text": "Hello"}]
        """
        subtitles = []
        
        # Split by double newline (subtitle blocks)
        blocks = re.split(r'\n\s*\n', content.strip())
        
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) < 3:
                continue
            
            try:
                index = int(lines[0].strip())
                timing = lines[1].strip()
                text = '\n'.join(lines[2:])
                
                # Parse timing
                time_match = re.match(r'(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})', timing)
                if time_match:
                    start_time = time_match.group(1)
                    end_time = time_match.group(2)
                    
                    subtitles.append({
                        "index": index,
                        "start": start_time,
                        "end": end_time,
                        "text": text
                    })
            except Exception as e:
                logger.warning(f"Failed to parse SRT block: {e}")
                continue
        
        return subtitles
    
    def parse_vtt(self, content: str) -> List[Dict]:
        """
        Parse WebVTT subtitle format
        """
        subtitles = []
        
        # Remove WEBVTT header
        content = re.sub(r'^WEBVTT.*?\n\n', '', content, flags=re.MULTILINE)
        
        # Split by double newline
        blocks = re.split(r'\n\s*\n', content.strip())
        
        for idx, block in enumerate(blocks, 1):
            lines = block.strip().split('\n')
            if len(lines) < 2:
                continue
            
            try:
                # VTT can have optional cue identifier
                if '-->' in lines[0]:
                    timing = lines[0]
                    text = '\n'.join(lines[1:])
                else:
                    timing = lines[1] if len(lines) > 1 else lines[0]
                    text = '\n'.join(lines[2:]) if len(lines) > 2 else ''
                
                # Parse timing (VTT uses . instead of ,)
                time_match = re.match(r'(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})', timing)
                if time_match:
                    start_time = time_match.group(1).replace('.', ',')
                    end_time = time_match.group(2).replace('.', ',')
                    
                    subtitles.append({
                        "index": idx,
                        "start": start_time,
                        "end": end_time,
                        "text": text
                    })
            except Exception as e:
                logger.warning(f"Failed to parse VTT block: {e}")
                continue
        
        return subtitles
    
    def parse_ssa_ass(self, content: str) -> List[Dict]:
        """
        Parse SSA/ASS subtitle format
        """
        subtitles = []
        
        # Find [Events] section
        events_match = re.search(r'\[Events\](.*?)(?:\[|$)', content, re.DOTALL)
        if not events_match:
            return subtitles
        
        events_section = events_match.group(1)
        
        # Parse dialogue lines
        dialogue_lines = re.findall(r'^Dialogue:.*$', events_section, re.MULTILINE)
        
        for idx, line in enumerate(dialogue_lines, 1):
            try:
                # SSA/ASS format: Dialogue: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
                parts = line.split(',', 9)
                if len(parts) < 10:
                    continue
                
                start_time = self._ass_time_to_srt(parts[1].strip())
                end_time = self._ass_time_to_srt(parts[2].strip())
                text = parts[9].strip()
                
                # Remove ASS formatting tags
                text = re.sub(r'\{[^}]*\}', '', text)
                text = text.replace('\\N', '\n')
                
                subtitles.append({
                    "index": idx,
                    "start": start_time,
                    "end": end_time,
                    "text": text
                })
            except Exception as e:
                logger.warning(f"Failed to parse ASS line: {e}")
                continue
        
        return subtitles
    
    def _ass_time_to_srt(self, ass_time: str) -> str:
        """Convert ASS time format (0:00:00.00) to SRT format (00:00:00,000)"""
        parts = ass_time.split(':')
        if len(parts) != 3:
            return "00:00:00,000"
        
        hours = parts[0].zfill(2)
        minutes = parts[1].zfill(2)
        seconds_ms = parts[2].split('.')
        seconds = seconds_ms[0].zfill(2)
        ms = seconds_ms[1].ljust(3, '0')[:3] if len(seconds_ms) > 1 else '000'
        
        return f"{hours}:{minutes}:{seconds},{ms}"
    
    def _srt_time_to_ass(self, srt_time: str) -> str:
        """Convert SRT time format to ASS format"""
        srt_time = srt_time.replace(',', '.')
        parts = srt_time.split(':')
        if len(parts) != 3:
            return "0:00:00.00"
        
        hours = str(int(parts[0]))
        minutes = parts[1]
        seconds_ms = parts[2].split('.')
        seconds = seconds_ms[0]
        ms = seconds_ms[1][:2] if len(seconds_ms) > 1 else '00'
        
        return f"{hours}:{minutes}:{seconds}.{ms}"
    
    def parse_subtitles(self, content: str, format: str) -> List[Dict]:
        """Parse subtitles based on format"""
        format = format.lower()
        
        if format == 'srt':
            return self.parse_srt(content)
        elif format == 'vtt':
            return self.parse_vtt(content)
        elif format in ['ssa', 'ass']:
            return self.parse_ssa_ass(content)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def sync_subtitles(self, subtitles: List[Dict], offset_ms: int) -> List[Dict]:
        """
        Sync subtitles by adding offset in milliseconds
        Positive offset = delay subtitles (push forward)
        Negative offset = advance subtitles (pull back)
        """
        synced = []
        
        for sub in subtitles:
            try:
                start = self._time_to_ms(sub['start'])
                end = self._time_to_ms(sub['end'])
                
                new_start = max(0, start + offset_ms)
                new_end = max(0, end + offset_ms)
                
                synced.append({
                    "index": sub['index'],
                    "start": self._ms_to_time(new_start),
                    "end": self._ms_to_time(new_end),
                    "text": sub['text']
                })
            except Exception as e:
                logger.warning(f"Failed to sync subtitle: {e}")
                synced.append(sub)
        
        return synced
    
    def _time_to_ms(self, time_str: str) -> int:
        """Convert SRT time format to milliseconds"""
        time_str = time_str.replace(',', '.')
        parts = time_str.split(':')
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds_ms = parts[2].split('.')
        seconds = int(seconds_ms[0])
        ms = int(seconds_ms[1]) if len(seconds_ms) > 1 else 0
        
        return (hours * 3600000) + (minutes * 60000) + (seconds * 1000) + ms
    
    def _ms_to_time(self, ms: int) -> str:
        """Convert milliseconds to SRT time format"""
        hours = ms // 3600000
        ms %= 3600000
        minutes = ms // 60000
        ms %= 60000
        seconds = ms // 1000
        ms %= 1000
        
        return f"{hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}"
    
    def export_srt(self, subtitles: List[Dict]) -> str:
        """Export subtitles as SRT format"""
        output = []
        
        for sub in subtitles:
            output.append(str(sub['index']))
            output.append(f"{sub['start']} --> {sub['end']}")
            output.append(sub['text'])
            output.append('')  # Empty line between entries
        
        return '\n'.join(output)
    
    def export_vtt(self, subtitles: List[Dict]) -> str:
        """Export subtitles as WebVTT format"""
        output = ['WEBVTT', '']
        
        for sub in subtitles:
            start = sub['start'].replace(',', '.')
            end = sub['end'].replace(',', '.')
            
            output.append(f"{start} --> {end}")
            output.append(sub['text'])
            output.append('')
        
        return '\n'.join(output)
    
    def export_ass(self, subtitles: List[Dict]) -> str:
        """Export subtitles as ASS format"""
        header = """[Script Info]
Title: Subtitle
ScriptType: v4.00+

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,20,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,2,2,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        
        dialogues = []
        for sub in subtitles:
            start = self._srt_time_to_ass(sub['start'])
            end = self._srt_time_to_ass(sub['end'])
            text = sub['text'].replace('\n', '\\N')
            
            dialogues.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}")
        
        return header + '\n'.join(dialogues)
    
    def export_subtitles(self, subtitles: List[Dict], format: str) -> str:
        """Export subtitles to specified format"""
        format = format.lower()
        
        if format == 'srt':
            return self.export_srt(subtitles)
        elif format == 'vtt':
            return self.export_vtt(subtitles)
        elif format in ['ssa', 'ass']:
            return self.export_ass(subtitles)
        else:
            raise ValueError(f"Unsupported export format: {format}")


# Singleton instance
_subtitle_service = None

def get_subtitle_service() -> SubtitleService:
    """Get singleton subtitle service"""
    global _subtitle_service
    if _subtitle_service is None:
        _subtitle_service = SubtitleService()
    return _subtitle_service
