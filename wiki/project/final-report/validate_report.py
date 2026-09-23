"""Structural/source checks supplement (never replace) every-page visual review."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
import pymupdf
from pypdf import PdfReader
from figures import META, SNAPSHOT

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',default='workdir/final-report');args=ap.parse_args()
 root=Path(__file__).resolve().parents[3];out=root/args.output;pdf=out/'FROG_Final_Project_Report.pdf'
 failures=[];reader=PdfReader(pdf);doc=pymupdf.open(pdf)
 if len(doc)!=50:failures.append(f'Expected 50 pages, got {len(doc)}')
 texts=[p.get_text() for p in doc]
 for i,p in enumerate(doc):
  if abs(p.rect.width-595.276)>.1 or abs(p.rect.height-841.89)>.1:failures.append(f'Non-A4 page {i+1}')
  if len(texts[i])<150:failures.append(f'Missing selectable text on page {i+1}')
  if '\ufffd' in texts[i] or '\x00' in texts[i]:failures.append(f'Broken character on page {i+1}')
  for link in p.get_links():
   if link['kind']==pymupdf.LINK_GOTO and not 0<=link['page']<50:failures.append(f'Broken internal link on page {i+1}')
  for block in p.get_text('dict')['blocks']:
   for line in block.get('lines',[]):
    for span in line['spans']:
     x0,y0,x1,y1=span['bbox']
     if x0<60 or x1>536 or y0<25 or y1>820:failures.append(f'Text outside safe page bounds on {i+1}: {span["text"][:70]}')
 fonts={}
 for i in range(len(doc)):
  for f in doc.get_page_fonts(i,full=True):
   if f[0] and f[3] not in fonts:
    data=doc.extract_font(f[0]);fonts[f[3]]={'type':f[2],'embedded_bytes':len(data[3])}
 # ReportLab may declare an unused base Helvetica resource. Actual visible spans use embedded fonts.
 visible_fonts={s['font'] for p in doc for b in p.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans']}
 for f in visible_fonts:
  matches=[v for k,v in fonts.items() if k.split('+')[-1]==f]
  if not matches or not all(v['embedded_bytes'] for v in matches):failures.append('Unembedded visible font: '+f)
 raw=pdf.read_bytes()
 if b'/JavaScript' in raw or b'/JS ' in raw:failures.append('Unexpected active PDF content')
 combined='\n'.join(texts)
 for forbidden in ['TODO','PLACEHOLDER','INSERT NAME','drafting instruction']:
  if forbidden in combined:failures.append('Unresolved draft token: '+forbidden)
 for n in range(1,28):
  if not re.search(rf'Figure {n}\.',combined):failures.append(f'Missing figure caption {n}')
 for n in range(1,31):
  if f'[{n}]' not in combined:failures.append(f'Missing reference {n}')
 v=json.loads((out/'validation.json').read_text());events=v['events']
 for e in events:
  if e['key'].startswith(('fig-','table-')) and e['text'][:25] not in texts[e['page']-1]:failures.append('Destination mismatch: '+e['key'])
 result={'pages':len(doc),'figures':27,'tables':v['tables'],'bookmarks':len(doc.get_toc()),'links':sum(len(p.get_links()) for p in doc),'visible_fonts':sorted(visible_fonts),'font_resources':fonts,'source_snapshot':SNAPSHOT,'pdf_sha256':hashlib.sha256(raw).hexdigest(),'failures':failures,'visual_review':'Separate human/agent page inspection required; this script does not assert it.'}
 (out/'structural-validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(json.dumps({k:result[k] for k in ['pages','figures','tables','bookmarks','links','failures']},indent=2))
 if failures:raise SystemExit(1)

if __name__=='__main__':main()
