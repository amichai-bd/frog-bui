"""Build the maintained FROG report. This command never invokes product flows."""
import argparse, hashlib, html, json, re, subprocess, sys
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
 PageBreak, CondPageBreak, KeepTogether, Table, TableStyle, Preformatted, Flowable)
from reportlab.platypus.tableofcontents import TableOfContents
from pypdf import PdfReader
from figures import Figures, META, SNAPSHOT, NAVY, TEAL, GRAY

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WIDTH=A4[0]-44*mm
STYLES={}

def register_fonts():
 fontdir=Path('C:/Windows/Fonts')
 for name,file in [('Body','times.ttf'),('BodyB','timesbd.ttf'),('BodyI','timesi.ttf'),('BodyBI','timesbi.ttf'),('Sans','arial.ttf'),('SansB','arialbd.ttf'),('Mono','consola.ttf')]:
  if not (fontdir/file).is_file():raise RuntimeError(f'Required locally installed font unavailable: {fontdir/file}; no font files are redistributed.')
  pdfmetrics.registerFont(TTFont(name,str(fontdir/file)))
 pdfmetrics.registerFontFamily('Body',normal='Body',bold='BodyB',italic='BodyI',boldItalic='BodyBI')
 pdfmetrics.registerFontFamily('Sans',normal='Sans',bold='SansB',italic='Sans',boldItalic='SansB')

def make_styles(leading):
 for name,kw in {
  'body':dict(fontName='Body',fontSize=11,leading=leading,spaceAfter=7,splitLongWords=True,allowWidows=0,allowOrphans=0),
  'h1':dict(fontName='SansB',fontSize=19,leading=23,textColor=NAVY,spaceAfter=15,keepWithNext=True),
  'h2':dict(fontName='SansB',fontSize=12.3,leading=16,textColor=NAVY,spaceBefore=11,spaceAfter=7,keepWithNext=True),
  'caption':dict(fontName='Body',fontSize=9.5,leading=12,spaceBefore=6,spaceAfter=12),
  'small':dict(fontName='Body',fontSize=9.5,leading=12,spaceAfter=6),
  'table':dict(fontName='Body',fontSize=9.5,leading=12,spaceAfter=0),
  'tablehead':dict(fontName='SansB',fontSize=9,leading=11,textColor=colors.white),
  'ref':dict(fontName='Body',fontSize=9.5,leading=12.2,spaceAfter=8,leftIndent=23,firstLineIndent=-23),
  'code':dict(fontName='Mono',fontSize=8.8,leading=11.5,spaceAfter=7),
  'toc':dict(fontName='Body',fontSize=10,leading=13,spaceBefore=1,leftIndent=10,firstLineIndent=-10),
  'tocsub':dict(fontName='Body',fontSize=9,leading=11.5,leftIndent=20,firstLineIndent=-10),
  'list':dict(fontName='Body',fontSize=9.1,leading=12.8,spaceAfter=1),
 }.items():STYLES[name]=ParagraphStyle(name,**kw)

def markup(s):
 s=html.escape(s)
 codes=[]
 def code(m):codes.append(m[1]);return f'CODETOKEN{len(codes)-1}END'
 s=re.sub(r'`([^`]+)`',code,s)
 s=re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',s)
 s=re.sub(r'\[([1-9]|[12][0-9]|30)\]',r'<link href="#ref-\1" color="#176b73">[\1]</link>',s)
 for i,c in enumerate(codes):s=s.replace(f'CODETOKEN{i}END','<font name="Mono" size="9">'+c+'</font>')
 # Long paths / hashes may break safely in text; code excerpts never altered.
 s=s.replace(' / ',' / ')
 return s

def para(s,style='body'):return Paragraph(markup(s),STYLES[style])

class ReportDoc(BaseDocTemplate):
 def __init__(self,path,**kw):
  super().__init__(str(path),pagesize=A4,leftMargin=22*mm,rightMargin=22*mm,topMargin=21*mm,bottomMargin=21*mm,**kw)
  self.addPageTemplates(PageTemplate(id='normal',frames=[Frame(self.leftMargin,self.bottomMargin,self.width,self.height,id='body',leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)],onPage=self.chrome))
  self.events=[]
 def beforeDocument(self):self.events=[]
 def chrome(self,c,d):
  if d.page==1:return
  c.saveState();c.setStrokeColor(colors.HexColor('#c9d7dd'));c.line(22*mm,A4[1]-15*mm,A4[0]-22*mm,A4[1]-15*mm)
  c.setFont('Sans',8);c.setFillColor(GRAY);c.drawString(22*mm,A4[1]-12*mm,'FROG  |  UNIVERSITY FINAL-PROJECT REPORT');c.drawRightString(A4[0]-22*mm,13*mm,str(d.page));c.restoreState()
 def afterFlowable(self,f):
  if hasattr(f,'report_key'):
   key=f.report_key;self.canv.bookmarkPage(key);self.events.append({'key':key,'page':self.page,'text':f.getPlainText()})
   if key.startswith('h-'):
    level=f.report_level;self.notify('TOCEntry',(level,f.getPlainText(),self.page,key));self.canv.addOutlineEntry(f.getPlainText(),key,level,closed=False)
   elif key.startswith('fig-'):self.notify('FigureEntry',(0,f.list_text,self.page,key))
   elif key.startswith('table-'):self.notify('TableEntry',(0,f.list_text,self.page,key))
   elif key in ['abstract','edition','contents','lists','acronyms','references','appendix']:
    self.canv.addOutlineEntry(f.getPlainText(),key,0,closed=False)
    if key in ['references','appendix']:self.notify('TOCEntry',(0,f.getPlainText(),self.page,key))

class ListOf(TableOfContents):
 def __init__(self,kind):super().__init__();self.kind=kind;self.levelStyles=[STYLES['list']]
 def notify(self,kind,stuff):
  if kind==self.kind:self.addEntry(*stuff)

def heading(s,key=None,level=0):
 p=para(s,'h1' if level==0 else 'h2');p.report_key=key or 'h-'+re.sub('[^a-z0-9]+','-',s.lower());p.report_level=level;return p

def front(sub):
 story=[Spacer(1,55*mm),para('FROG','h1')]
 story += [Paragraph(html.escape(sub['title'].split(': ',1)[1]),ParagraphStyle('title',fontName='SansB',fontSize=25,leading=32,textColor=NAVY,spaceAfter=24)),para('University final-project technical report','h2'),Spacer(1,20*mm)]
 if sub['authors']:story += [para(', '.join(sub['authors']))]
 for k in ['institution','department','degree']:
  if sub[k]:story.append(para(sub[k]))
 if sub['supervisor']:story.append(para('Supervisor: '+sub['supervisor']))
 if sub['submission_date']:story.append(para('Submitted '+sub['submission_date']))
 else:story.append(para('Report edition: '+sub['report_date']))
 story += [Spacer(1,15*mm),para('Source edition S: 4261cd4e25f0ed9685a068f5d381d78727bcbf02','small'),para('Design • implementation • verification • AI-assisted engineering','small'),PageBreak()]
 chunks=(HERE/'frontmatter.md').read_text(encoding='utf-8').strip().split('\n# ')
 for i,c in enumerate(chunks):
  lines=c.lstrip('# ').splitlines();story.append(heading(lines[0],['abstract','edition'][i]))
  for p in '\n'.join(lines[1:]).strip().split('\n\n'):story.append(para(p.replace('\n',' ')))
  story.append(PageBreak())
 story.append(heading('Contents','contents'))
 toc=TableOfContents();toc.levelStyles=[STYLES['toc']];toc.dotsMinLevel=0
 # Chapter-level contents keep the linked navigation compact; PDF bookmarks include sections.
 def only_chapters(kind,stuff):
  if kind=='TOCEntry' and stuff[0]==0:toc.addEntry(*stuff)
 toc.notify=only_chapters
 story.extend([toc,Spacer(1,15*mm),para('Reading the report','h2'),para('Chapters 1-3 establish the need, system boundaries and processor. Chapters 4-7 follow physical input, display output, software and FPGA realization. Chapters 8-10 assess verification, engineering methods and results. Numbered references and a source appendix complete the report.'),para('The chapter entries above are linked. The PDF bookmark tree also includes numbered subsections. Figure and table entries on the following page link to their printed locations. Page numbers refer to physical PDF pages, including this front matter.'),Spacer(1,6*mm),para('Evidence convention','h2'),para('Source-derived means verified in maintained code or specifications. Calculated means obtained from stated source constants. Simulated means reported from an executable model or testbench. Recorded means retained program/display or tool output. User-reported means a human observation whose raw data are unavailable. Unverified means the retained material does not establish the claim.'),PageBreak()])
 story.append(heading('Figures and tables','lists'));story.append(ListOf('FigureEntry'));story.append(Spacer(1,8));story.append(para('Tables','h2'));story.append(ListOf('TableEntry'));story.append(PageBreak())
 story.append(heading('Acronyms and notation','acronyms'))
 rows=[('ADC','Analog-to-digital converter'),('ALU','Arithmetic and logic unit'),('ASCII','American Standard Code for Information Interchange'),('BSS','Zero-initialized static-storage section; distinct from the stack'),('CI','Continuous integration'),('CRC','Cyclic redundancy check'),('CSR','Control and status register'),('DMEM / IMEM','Data memory / instruction memory'),('ELF','Executable and Linkable Format'),('FIFO','First-in, first-out queue'),('FPGA','Field-programmable gate array'),('ISA','Instruction-set architecture'),('JTAG','Joint Test Action Group programming/debug interface'),('LE / M9K','MAX 10 logic element / nominal 9-Kbit memory block'),('MIF / SOF','Memory Initialization File / SRAM Object File'),('MMIO','Memory-mapped input/output'),('PR','Pull request'),('PS/2','Synchronous keyboard/mouse interface; here keyboard receive only'),('QSF / SDC','Quartus Settings File / Synopsys Design Constraints'),('RTL','Register-transfer level'),('UART','Universal asynchronous receiver/transmitter'),('VGA','Video Graphics Array; here a text raster output'),('VM','Virtual machine; here the BASIC interpreter state')]
 story.append(Table([[para(a,'table'),para(b,'table')] for a,b in rows],colWidths=[95,WIDTH-95],style=TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),3),('TOPPADDING',(0,0),(-1,-1),3),('LINEBELOW',(0,0),(-1,-1),.2,colors.HexColor('#d9e0e4'))])))
 story += [Spacer(1,10),para('Notation','h2'),para('Hexadecimal addresses begin with 0x. KiB means 1,024 bytes. MHz and Hz denote clock or event rates as explicitly qualified. A glyph is a small bitmap defining a displayed character. A test oracle is the expected result against which an observation is checked. S denotes the selected report source snapshot; Q100-Q104 are implementation stage labels, not five equal board-clock intervals.','small'),PageBreak()]
 return story

def parse_chapter(path,figs,counters):
 lines=path.read_text(encoding='utf-8').splitlines();story=[];i=0
 while i<len(lines):
  s=lines[i].strip();i+=1
  if not s:continue
  if s.startswith('# '):story.append(heading(s[2:]));continue
  if s.startswith('## '):story.append(heading(s[3:],level=1));continue
  if s.startswith(':::figure '):
   key=s.split()[1];idx=next(j for j,m in enumerate(META,1) if m[0]==key);m=META[idx-1]
   caption=para(f'**Figure {idx}.** {m[1]} Source: {m[2]}','caption');caption.report_key='fig-'+key;caption.list_text=f'{idx}. '+SHORT_NAMES[key]
   story.append(KeepTogether([Spacer(1,6),figs.draw(key),caption]));continue
  if s.startswith(':::table '):
   key,title=s[len(':::table '):].split('|',1);key=key.strip();title=title.strip();counters['table']+=1;n=counters['table']
   data=[]
   while i<len(lines) and lines[i].strip():data.append([x.strip() for x in lines[i].split('|')]);i+=1
   caption=para(f'**Table {n}.** {title}','caption');caption.report_key='table-'+key;caption.list_text=f'{n}. '+title.split('.')[0]
   story.extend([CondPageBreak(130),caption])
   cols=len(data[0]);ws=[WIDTH/cols]*cols
   if key=='flows':ws=[WIDTH*.64,WIDTH*.36]
   if key=='requirements':ws=[WIDTH*.22,WIDTH*.5,WIDTH*.28]
   ts=[('BACKGROUND',(0,0),(-1,0),NAVY),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,-1),.35,colors.HexColor('#bdccd3'))]
   if len(data)>1:ts.append(('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f1f5f6')]))
   story.append(Table([[para(x,'tablehead' if r==0 else 'table') for x in row] for r,row in enumerate(data)],colWidths=ws,repeatRows=1,style=TableStyle(ts),hAlign='LEFT'));story.append(Spacer(1,10));continue
  if s.startswith(':::code '):
   path,a,b,title=s[len(':::code '):].split('|');a=int(a);b=int(b);counters['code']+=1
   raw=figs.source(path).decode().splitlines();selected=raw[a-1:b]
   # Preserve exact lines, including comments and historical names.
   code='\n'.join(f'{j:>3}  {t.expandtabs(4)}' for j,t in enumerate(selected,a))
   label=para(f'**Listing {counters["code"]}.** {title} Source: `{path}`, lines {a}-{b}, S.','caption')
   story.append(KeepTogether([Preformatted(code,STYLES['code']),label]));continue
  p=[s]
  while i<len(lines) and lines[i].strip() and not lines[i].startswith(('#',':::')):p.append(lines[i].strip());i+=1
  story.append(para(' '.join(p)))
 return story

SHORT_NAMES=dict(zip([m[0] for m in META],[
 'Physical system','System responsibilities','Memory and access ownership','CPU pipeline','Worked data hazards','UART framing and packet','UART validation and routing','PS/2 electrical connection','PS/2 receiver and character path','Joystick ADC and button','Text and Font lookup','A/B scanline sequence','VGA timing calculation','Toolchain and startup','Formatted output path','Formatted input path','C and BASIC execution','Recorded application output','Clocks and reset','Deployment routes','Reference model and scoreboard','Greeting evidence history','PS/2 diagnostic reasoning','Actual disconnected GUI','CLI record and launcher','Human/agent engineering workflow','Historical FPGA resources']))

def ending(refs):
 story=[PageBreak(),heading('References','references'),para('Numbered references use IEEE-style ordering. Repository entries refer to snapshot S unless a historical revision is stated. Links open the cited source; access to the repository may require permission. External sources were consulted on 23 September 2026.','small')]
 for r in refs:
  url=r.get('url') or f'https://github.com/amichai-bd/frog-bui/blob/{SNAPSHOT}/{r["path"]}'
  s=f'<a name="ref-{r["id"]}"/>[{r["id"]}] <b>{html.escape(r["title"])}</b>. {html.escape(r["detail"])} <link href="{html.escape(url,quote=True)}" color="#176b73">Source</link>.'
  story.append(Paragraph(s,STYLES['ref']))
 story += [PageBreak(),heading('Appendix A  -  Source and reproducibility','appendix')]
 for s in [
  '**Source boundary.** The report uses commit 4261cd4e25f0ed9685a068f5d381d78727bcbf02. Historical results retain their own configurations. The report source is maintained under `wiki/project/final-report/` in the report issue branch. No product behavior is changed by the document build.',
  '**Editable master.** Chapters, front matter, submission metadata, numbered references, the evidence ledger and Python figure/layout code form the maintained master. Text is editable Markdown; diagrams are editable vector drawing instructions. The PDF embeds locally installed typography but the source package does not distribute font files.',
  '**Reproduce.** From a checkout containing the report sources and source commit S, use Python 3 with ReportLab, Pillow, PyMuPDF and pypdf. On Windows, the build expects installed Times New Roman, Arial and Consolas fonts. Run the command below. It reads pinned project assets using Git, builds the PDF, renders every page to PNG and writes a machine-readable document validation summary.',
 ]:story.append(para(s))
 story.append(Preformatted('python wiki/project/final-report/build_report.py\n    --output workdir/final-report --require-pages 50',STYLES['code']))
 story.append(para('The displayed command wraps for print; enter it on one line. Output is `workdir/final-report/FROG_Final_Project_Report.pdf`. The generated `pages/` directory and `validation.json` support visual and structural checking. They are ignored local output, not product evidence.'))
 story.append(para('**Inspectability.** The evidence ledger maps major claims and every figure to paths, revisions and evidence types. Its discrepancy register retains the PS/2 resistor-value difference, input-polarity boundary, source/historical-build distinction and greeting-test conflict. Figure build code selects original replay timestamps and keeps historic Ada text intact. No live UART, JTAG, Quartus compile or simulation is required to reproduce this report.'))
 story.append(para('**Limits of reproduction.** Rebuilding the document reproduces its presentation of retained evidence; it does not repeat a physical experiment. The original ignored Quartus report was hash-checked during report research, while the maintained overview provenance retains its curated values and attribution. Hardware acceptance, fresh timing analysis and resolution of the recorded VGA failures are separate engineering tasks with their own authorization and evidence requirements.'))
 return story

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',default='workdir/final-report');ap.add_argument('--require-pages',type=int);ap.add_argument('--leading',type=float,default=15.1);ap.add_argument('--no-render',action='store_true');args=ap.parse_args()
 out=(ROOT/args.output).resolve();out.mkdir(parents=True,exist_ok=True)
 register_fonts();make_styles(args.leading);figs=Figures(ROOT,out/'figure-cache',WIDTH)
 sub=json.loads((HERE/'submission.json').read_text(encoding='utf-8'));refs=json.loads((HERE/'references.json').read_text(encoding='utf-8'))
 story=front(sub);counts={'table':0,'code':0}
 for j,p in enumerate(sorted((HERE/'chapters').glob('*.md'))):
  if j:story.extend([Spacer(1,14),CondPageBreak(205)])
  story+=parse_chapter(p,figs,counts)
 story+=ending(refs)
 pdf=out/'FROG_Final_Project_Report.pdf';doc=ReportDoc(pdf,title=sub['title'],author=', '.join(sub['authors']) or 'FROG project technical report',subject='Source-backed engineering report; snapshot '+SNAPSHOT)
 doc.multiBuild(story,maxPasses=8)
 reader=PdfReader(pdf);texts=[p.extract_text() or '' for p in reader.pages]
 data={'pdf':str(pdf),'pages':len(reader.pages),'source_snapshot':SNAPSHOT,'figures':len(META),'tables':counts['table'],'listings':counts['code'],'body_leading_pt':args.leading,'sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),'page_text_characters':[len(x) for x in texts],'events':doc.events,'submission_ready':sub['submission_ready'],'rendered':False}
 if not args.no_render:
  import pymupdf as fitz
  pages=out/'pages';pages.mkdir(exist_ok=True)
  with fitz.open(pdf) as f:
   data['fonts']=[list(x) for x in f.get_page_fonts(1,full=True)];data['bookmarks']=len(f.get_toc());data['links']=sum(len(p.get_links()) for p in f)
   for i,p in enumerate(f):p.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(pages/f'page-{i+1:02}.png')
  data['rendered']=True
 (out/'validation.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
 (out/'extracted-text.txt').write_text('\n\n'.join(f'PAGE {i+1}\n{x}' for i,x in enumerate(texts)),encoding='utf-8')
 print(json.dumps({k:data[k] for k in ['pdf','pages','figures','tables','listings','rendered']},indent=2))
 if args.require_pages and len(reader.pages)!=args.require_pages:raise SystemExit(f'Page count {len(reader.pages)} != required {args.require_pages}')

if __name__=='__main__':main()
