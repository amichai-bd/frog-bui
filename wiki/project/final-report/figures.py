"""Print figures built from pinned sources; no invented instrument captures."""
import hashlib, json, re, subprocess, xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path
from PIL import Image as PILImage
from reportlab.graphics.shapes import Drawing, Rect, Line, String, Polygon, Circle, Image
from reportlab.lib.colors import HexColor, Color, white

SNAPSHOT = '4261cd4e25f0ed9685a068f5d381d78727bcbf02'
NAVY=HexColor('#173449'); TEAL=HexColor('#176b73'); GRAY=HexColor('#56636e')
PALE=HexColor('#edf3f5'); GOLD=HexColor('#ad691b')
META = [
 ('setup','The physical computer and its human interfaces. The supplied photograph includes keyboard, FPGA board, breadboard and joystick; it does not establish circuit values or firmware.','Physical photograph; capture date and loaded image unrecorded. Maintained at S.','wiki/presentations/assets/frog-setup-keyboard.png'),
 ('system','Responsibility is split across the host, target software and hardware. Requests and returned data have separate directions.','Reconstructed from system, memory and software contracts at S.','wiki/src/rtl/HAS.md;cfg/memory_map.yaml;src/sw/runtime/stdio.c'),
 ('access','Address ownership and access permissions. Device-register reads can have side effects; Text and Font are separate RAM targets inside the I/O address envelope.','Reconstructed from YAML and arbitration RTL at S.','cfg/memory_map.yaml;src/rtl/rv_cpu/rv_memory_subsystem.sv'),
 ('pipeline','Five functional pipeline stages and their implementation timing. Fetch/decode share the first cycle; Q102 receives a full register-read/execute cycle.','Reconstructed from HAS and CPU RTL at S; not an oscilloscope trace.','wiki/src/rtl/HAS.md;src/rtl/rv_cpu/rv_ctrl.sv'),
 ('hazards','Worked dependencies: forwarding supplies an ALU result; a load consumer waits and replays. Preserved operands prevent an older forwarded value from disappearing during the stall.','Explanatory instruction sequence; mechanisms verified in RTL at S.','src/rtl/rv_cpu/rv_exe.sv;src/rtl/rv_cpu/rv_ctrl.sv'),
 ('uart_frame','Serial reception precedes packet assembly. A byte uses 8N1 framing; each fixed packet has fourteen protected bytes followed by a two-byte CRC.','Reconstructed from UART RX, packet RX and package at S.','src/rtl/uart_ctrl/uart_ctrl_rx.sv;src/rtl/uart_ctrl/uart_ctrl_packet_rx.sv;src/rtl/uart_ctrl/uart_ctrl_pkg.sv'),
 ('uart_route','CRC checking and request routing. Control/memory requests and application-input payloads have different destinations.','Reconstructed from UART/host-control RTL at S.','wiki/src/rtl/MAS/MAS_uart.md;src/rtl/rv_cpu/rv_uart_host_ctrl.sv'),
 ('ps2_circuit','Maintained receive-only PS/2 wiring: 3.3 V supply, separate pull-ups and direct FPGA inputs. The resistors do not convert voltage or protocol.','Redrawn from maintained setup guide/QSF at S. Historical issue #269 reports approximately 5.1 kilohm resistors; the guide specifies 4.7 kilohm.','wiki/presentations/frog-ps2-keyboard-setup.html;wiki/src/fpga/de10_lite/pins.md'),
 ('ps2_fifo','Three representations of one key: framed serial bits, Set-2 events and an ASCII character. Shift/register assembly occurs before event FIFO storage.','Reconstructed from receiver, FIFO and software decoder at S.','src/rtl/ps2_keyboard/ps2_keyboard_rx.sv;src/rtl/ps2_keyboard/ps2_keyboard.sv;src/sw/runtime/keyboard.c'),
 ('joystick','Analog axes and the digital button take different paths. MMIO retains latest 12-bit samples; software converts them to direction using calibrated thresholds.','Photo detail from supplied board image; path and constants from implementation at S. No waveform implied.','wiki/presentations/assets/frog-setup-board.png;src/sw/runtime/joystick.c;wiki/src/fpga/de10_lite/joystick.md'),
 ('text_font','A character code selects a glyph; the glyph row selects eight pixel bits. Text and Font are different memories, with bit 0 displayed at the left.','Reconstructed from graphics_engine and curated glyph table at S.','src/rtl/rv_cpu/rv_vga_subsystem/rv_graphics_engine.sv;src/sw/assets/frog_font_cp437.c'),
 ('glyph_scan','Scanline order for adjacent A and B cells: all pixels of both row-zero glyph slices are scanned before their next slices. Initial blank rows are retained.','Actual A/B glyph bytes from the curated font at S; explanatory raster sequence.','src/sw/assets/frog_font_cp437.c;src/rtl/rv_cpu/rv_vga_subsystem/rv_graphics_engine.sv'),
 ('vga_timing','Raster geometry separates pixel period, line time and frame refresh. Software may update cells at an unrelated rate.','Source calculation at S, not monitor or oscilloscope measurement.','src/rtl/rv_cpu/rv_pkg.sv;wiki/presentations/assets/frog-overview-provenance.json'),
 ('toolchain','From C source to a running main(): standard GNU tools create an ELF; the builder places memory images; startup establishes the runtime state.','Reconstructed from builder, linker and startup at S. GNU tools are reused infrastructure.','tools/build/software_image.py;src/sw/frog.ld;src/sw/crt0.S'),
 ('printf','Output formatting and display scanning are separate responsibilities. The callback sends characters to a console; hardware later scans Text/Font memory continuously.','Reconstructed call/data path at S.','src/sw/runtime/stdio.c;src/sw/runtime/console_io.c;src/sw/runtime/vga_text.c'),
 ('scanf','scanf calls input services before parsing the resulting line. Background decoding does not imply that all input has finished before the call.','Reconstructed call/data path at S; Adi is a new illustrative input.','src/sw/runtime/stdio.c;src/sw/runtime/console_io.c;src/sw/runtime/console_input.c'),
 ('execution','Compiled C and interpreted BASIC share the same RISC-V CPU. BASIC text is data consumed by a compiled interpreter, not another hardware instruction set.','Reconstructed from maintained execution-model contract at S.','wiki/src/sw/platform-stack/snake-execution-models.md;src/sw/runtime/basic.c'),
 ('applications','Genuine recorded application states: edited BASIC output and BASIC Snake paused. BASIC blank rows 7-26 are omitted; visible text is unchanged. Snake uses retained glyph pixels. These are readback reconstructions, not monitor photographs.','5 September 2026 recordings retained at S. BASIC frame 63.850 s; Snake food-paused capture.','wiki/presentations/assets/frog-basic-session.svg;wiki/presentations/assets/frog-snake-evidence.js'),
 ('clocks','Board clocks and reset domains. The CPU wrapper is a divider; a separate ADC PLL supplies its conversion clock.','Reconstructed from top, wrappers and SDC at S; frequencies calculated from source.','src/fpga/rv_cpu/de10_lite/frog_cpu_de10_lite_top.sv;src/fpga/rv_cpu/de10_lite/frog_cpu_de10_lite.sdc'),
 ('deployment','Three deployment routes have different outputs and effects. MIF reload changes initialization within a compatible fitted circuit; programming is still separate.','Reconstructed builder flow at S. No hardware action was run for the report.','tools/build/frog_builder.py;wiki/src/fpga/quartus/mif-reload.md'),
 ('scoreboard','Independent instruction-level prediction meets a retirement scoreboard. Device-specific oracles are still needed for volatile peripheral behavior.','Reconstructed verification architecture at S, not a literal single-cycle hardware CPU.','wiki/src/dv/tb/reference-model.md;src/dv/rv_cpu/tb/rv_cpu_tb_pkg.sv'),
 ('integration','The greeting evidence has a history: an earlier pass and a later retained integration failure must both be visible. Reference comparisons alone do not clear a failing display oracle.','Summary of historical report/issue outcomes; no fresh simulation.','https://github.com/amichai-bd/frog-bui/issues/208;wiki/src/fpga/de10_lite/joystick-validation.md'),
 ('diagnostic','The PS/2 activity diagnostic separates clock arrival from valid queued bytes. It narrows the hypothesis without proving data voltage, parity or software decoding.','Reconstructed diagnostic reasoning from issue #269 and implementation at S.','https://github.com/amichai-bd/frog-bui/issues/269;cfg/memory_map.yaml'),
 ('gui','Actual FROG Control Center capture, with enlarged status/operation regions. Disconnected status and absent VGA evidence are retained.','18 September 2026 local HTTP capture at 2465875; no UART access.','wiki/presentations/assets/frog-gui-disconnected.png'),
 ('cli_launcher','A retained CLI validation record and the actual Windows entry point. PASS belongs to the historical command record; the launcher excerpt is source, not execution output.','CLI capture 5 September 2026 at 4d82662; launcher source at S.','wiki/presentations/assets/frog-cli-validation.svg;run_gui.cmd'),
 ('workflow','Human-led issue, agent, validation and review cycle. A worktree isolates edits; it does not substitute for review or physical acceptance.','Reconstructed from policies at S; no invented autonomous triggers.','AGENTS.md;wiki/issues/BKM-issues.md;wiki/devops/BKM-gh.md'),
 ('resources','Dated implementation resources. Logical memory bits and allocated block capacity answer different questions; registers are not added to logic elements.','Quartus 25.1std.0 Lite, basic-computer, 7 September 2026 19:15:33; inferred source 33ea8f1, before PS/2 diagnostic.','wiki/presentations/assets/frog-overview-provenance.json'),
]

class Figures:
 def __init__(self,root,out,width):
  self.root=Path(root); self.out=Path(out); self.width=width; self.cache={}; self.out.mkdir(parents=True,exist_ok=True)
 def source(self,path):
  if path not in self.cache:
   bundled=Path(__file__).resolve().parent/'pinned-inputs'
   if (bundled/'manifest.json').exists():
    manifest=json.loads((bundled/'manifest.json').read_text(encoding='utf-8'))
    if manifest['revision']!=SNAPSHOT:raise ValueError('Bundled input revision mismatch')
    raw=(bundled/path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=manifest['files'].get(path):raise ValueError('Bundled input hash mismatch: '+path)
    self.cache[path]=raw
   else:self.cache[path]=subprocess.check_output(['git','show',f'{SNAPSHOT}:{path}'],cwd=self.root)
  return self.cache[path]
 def image(self,name,crop=None):
  im=PILImage.open(BytesIO(self.source('wiki/presentations/assets/'+name))).convert('RGB')
  if crop:im=im.crop(crop)
  p=self.out/(name.split('.')[0]+('-'+str(crop).replace(' ','') if crop else '')+'.png');im.save(p);return str(p),im.size
 def draw(self,key):
  w=self.width; heights={'setup':265,'system':225,'access':228,'pipeline':205,'hazards':206,'uart_frame':195,'uart_route':235,'ps2_circuit':250,'ps2_fifo':215,'joystick':250,'text_font':220,'glyph_scan':230,'vga_timing':185,'toolchain':213,'printf':202,'scanf':213,'execution':200,'applications':260,'clocks':195,'deployment':209,'scoreboard':210,'integration':175,'diagnostic':185,'gui':255,'cli_launcher':235,'workflow':208,'resources':175}
  h=heights[key];d=Drawing(w,h)
  def text(x,y,s,size=10,color=NAVY,font='Sans',anchor='start'):
   for i,t in enumerate(str(s).split('\n')):d.add(String(x,h-y-i*(size+3),t,fontName=font,fontSize=size,fillColor=color,textAnchor=anchor))
  def line(x,y,X,Y,color=GRAY,width=1):d.add(Line(x,h-y,X,h-Y,strokeColor=color,strokeWidth=width))
  def arrow(x,y,X,Y,label='',color=TEAL):
   line(x,y,X,Y,color,1.2);import math
   a=math.atan2(Y-y,X-x);p=[X,h-Y,X-6*math.cos(a-.45),h-(Y-6*math.sin(a-.45)),X-6*math.cos(a+.45),h-(Y-6*math.sin(a+.45))];d.add(Polygon(p,fillColor=color,strokeColor=color))
   if label:text((x+X)/2,(y+Y)/2-5,label,8.5,color,anchor='middle')
  def box(x,y,bw,bh,title,body='',fill=PALE):
   from reportlab.pdfbase.pdfmetrics import stringWidth
   fs=10
   while stringWidth(title,'SansB',fs)>bw-16 and fs>8.5:fs-=.25
   d.add(Rect(x,h-y-bh,bw,bh,fillColor=fill,strokeColor=Color(.7,.77,.8),strokeWidth=.7,rx=3));text(x+8,y+16,title,fs,NAVY,'SansB')
   if body:text(x+8,y+32,body,9)
  def pic(name,x,y,bw,bh,crop=None):
   p,(iw,ih)=self.image(name,crop);scale=min(bw/iw,bh/ih);d.add(Image(x,h-y-ih*scale,iw*scale,ih*scale,p))
  def flow(labels,y=20,bh=62):
   gap=18;bw=(w-gap*(len(labels)-1))/len(labels)
   for i,(title,body) in enumerate(labels):
    x=i*(bw+gap);box(x,y,bw,bh,title,body)
    if i:arrow(x-gap,y+bh/2,x,y+bh/2)
  if key=='setup':
   pic('frog-setup-keyboard.png',0,0,205,265);box(218,10,w-218,60,'Physical system','Keyboard supplies key events.\nJoystick supplies axes and button.')
   box(218,87,w-218,74,'FPGA board','Configured logic executes RISC-V.\nBreadboard routes external interfaces.\nElectrical details: Figures 8 and 10.')
   text(226,194,'Supplied project photograph',10,TEAL,'SansB');text(226,214,'Capture date / image version unknown.\nPhotograph is context, not voltage proof.',9)
  elif key=='system':
   box(0,10,132,159,'Host laptop','Builder and GNU tools\nUART CLI / GUI\nProgram images\nInspection')
   box(180,10,w-180,62,'Software executing on FROG','Applications / BASIC interpreter / runtime')
   box(180,104,112,65,'CPU / host bridge','CPU executes code\nBridge routes requests')
   box(337,104,w-337,65,'Memories','IMEM / DMEM\nText / Font')
   arrow(132,119,180,119,'request');arrow(180,151,132,151,'reply')
   text(8,112,'UART packets',9)
   arrow(235,72,235,104,'executed by');arrow(292,124,337,124,'addr / control');arrow(337,154,292,154,'data')
   box(0,180,w,41,'Peripherals','UART / PS2 queues, MMIO board I/O, ADC samples, VGA raster')
   arrow(235,169,235,180);arrow(397,180,397,169)
  elif key=='access':
   rows=[('0x00000000-0000FFFF','IMEM 64 KiB','CPU fetch / read; host read / write'),('0x10000000-1000FFFF','DMEM 64 KiB','CPU + host read / write'),('0x20000000 + offsets','Device registers','MMIO commands / status / queue pops'),('0x20001000-20001FFF','Text 4 KiB','CPU / host writes; scanner reads'),('0x20002000-20002FFF','Font 4 KiB','CPU / host writes; scanner reads')]
   for i,(a,b,c) in enumerate(rows):
    y=i*36;box(0,y,153,31,a);text(164,y+13,b,10,TEAL,'SansB');text(164,y+27,c,9)
   text(0,199,'Request: address + read/write + byte enables + write data',9,TEAL);arrow(0,207,w,207)
   arrow(w,221,0,221);text(w/2,219,'Response: read data + completion / status',9,TEAL,anchor='middle')
  elif key=='pipeline':
   labels=[('Fetch','Q100'),('Decode','Q101'),('Execute','Q102'),('Memory','Q103'),('Writeback','Q104')];bw=(w-40)/5
   for i,(a,b) in enumerate(labels):
    x=i*(bw+10);box(x,45,bw,62,a,b)
    if i:arrow(x-10,75,x,75)
   line(0,24,2*bw+10,24);text(bw,18,'One architectural cycle',9,anchor='middle')
   text(0,131,'Board IMEM: falling-edge address capture → unregistered data',10)
   text(0,153,'Q102: operand reads, forwarding, ALU / branch / address decision',10)
   arrow(w-35,187,2*(bw+10)+25,187,'retired data / forwarding')
   text(0,202,'A taken redirect invalidates one younger instruction.',9,GRAY)
  elif key=='hazards':
   box(0,0,219,81,'ALU dependence','add x5, x1, x2\nsub x6, x5, x3',fill=PALE);box(245,0,w-245,81,'Load dependence','lw  x5, 0(x1)\nadd x6, x5, x3')
   text(8,108,'Q103 ALU result → Q102 input',10,TEAL,'SansB');text(253,108,'Hold Q102; bubble Q103',10,TEAL,'SansB')
   text(8,130,'Newest producer wins.\nx0 never forwards a written value.\nQ104 remains the older fallback.',9)
   text(253,130,'Replay after load reaches Q104.\nSave the other resolved operand.\nResume younger work when ready.',9)
   line(0,177,w,177);text(0,198,'Hazards follow overlapping instruction execution; they are not unique to RISC-V.',9)
  elif key=='uart_frame':
   text(0,12,'One asynchronous UART byte: 8 data bits, no parity, one stop bit',10,NAVY,'SansB')
   bw=w/10
   for i,s in enumerate(['start 0']+[f'd{i}' for i in range(8)]+['stop 1']):box(i*bw,26,bw,33,s)
   text(0,78,'1 Mbaud on board: 25 clock cycles / bit at 25 MHz; LSB first.',9)
   fields=[('0','A5 / 5A'),('1','version'),('2','op / status'),('3','sequence'),('4-7','address'),('8-11','data'),('12','enable'),('13','count'),('14-15','CRC')]
   bw=w/9
   for i,(a,b) in enumerate(fields):box(i*bw,98,bw,58,a);text(i*bw+4,141,b,8.5)
   line(0,170,7.9*bw,170);text(0,187,'CRC protects bytes 0-13. Multibyte payload fields are little-endian.',9)
  elif key=='uart_route':
   flow([('Receiver','Synchronize RX\nAssemble byte'),('Packet / CRC','Collect 16 bytes\nRecompute CRC'),('Accept / reject','CRC + syntax\nSequence handling')],10)
   box(0,115,216,65,'Control / memory opcodes','Host-control bridge → target transaction\nReply carries data or completion')
   box(252,115,w-252,65,'Application input: opcode 0x20','1-4 payload bytes → 16-byte FIFO\nSoftware reads input; full → busy')
   arrow(w-35,72,w-35,100);line(108,100,w-35,100);arrow(108,100,108,115);arrow(360,100,360,115)
   text(0,202,'Compare CRC(received bytes 0-13) with received bytes 14-15.',10,TEAL,'SansB')
   text(0,224,'Polynomial 0x1021; init 0xFFFF; no reflection; XOR-out 0. Error detection only.',9)
  elif key=='ps2_circuit':
   text(0,12,'Keyboard must support PS/2 protocol and operation at 3.3 V',10,GOLD,'SansB')
   box(0,86,117,78,'PS/2 keyboard');text(8,120,'Clock',9);text(8,144,'Data',9)
   box(w-137,86,137,78,'FPGA GPIO inputs');text(w-129,120,'JP1.1 / V10',9);text(w-129,144,'JP1.2 / W10',9)
   line(58,40,290,40);line(58,40,58,86);text(65,76,'VCC',9);text(145,32,'JP1.29: 3.3 V',10)
   line(58,164,58,186);line(w-70,164,w-70,186)
   for x,y in [(180,106),(245,130)]:
    line(x,40,x,53);d.add(Rect(x-4,h-79,8,26,fillColor=white,strokeColor=NAVY));line(x,79,x,y);d.add(Circle(x,h-y,2,fillColor=TEAL,strokeColor=TEAL));text(x+8,68,'4.7 kΩ',9)
    line(117,y,w-137,y)
   line(0,186,w,186);text(0,199,'JP1.30: common ground; keyboard supply connected to the same 3.3 V rail',9)
   text(0,213,'Direct logic wiring. No level-conversion component is present.',10,TEAL,'SansB')
   text(0,234,'Passive USB adapter: pin adaptation only; no USB → PS/2 protocol conversion.',9)
  elif key=='ps2_fifo':
   flow([('Wire frame','Start + 8 data\nOdd parity + stop'),('RX registers','Synchronizers\nshift_data + checks'),('8-event FIFO','Complete bytes\nError / overflow flags')],10,65)
   flow([('MMIO reads','Status then pop\nNo bit-by-bit CPU work'),('Set-2 decoder','1C make; F0 1C break\nModifiers / key state'),('Character input','ASCII A = 0x41\nLine editing / parsing')],119,65)
   arrow(w-25,75,w-25,98);line(35,98,w-25,98);arrow(35,98,35,119)
   text(0,210,'Framing, key-event encoding and character encoding are separate layers.',10,TEAL)
  elif key=='joystick':
   pic('frog-setup-board.png',0,0,136,188,(0,1190,1040,2048))
   box(155,0,w-155,55,'X / Y analog voltages','Arduino A0 / ADC ch1; A1 / ADC ch2')
   box(155,79,w-155,55,'ADC → latest sample registers','12 bits; MMIO X=0x20000058, Y=0x2000005C')
   arrow(311,55,311,79);arrow(311,134,311,154)
   box(155,154,w-155,55,'Software direction','Centers X=1350, Y=1360; dead zone 450')
   text(0,236,'Button: D2 / AB7 → 2-flop sync → 10 ms debounce → status bit 0',9,TEAL,'SansB')
  elif key=='text_font':
   flow([('Text cell','row 0, col 0\ncode 0x41 = A'),('Font address','0x41 × 16 + row\n16 bytes / glyph'),('Pixel choice','glyph[row][x % 8]\n0 selects background')],10,70)
   text(0,110,'For pixel (x,y): cell = (y // 16) × 80 + (x // 8)',11,TEAL,'SansB')
   text(0,136,'glyph row = y % 16; bit position = x % 8; bit 0 is the leftmost pixel.',10)
   box(0,159,w,56,'Addressed memory is not the image itself','Text changes character identity; Font changes shape. Two read stages align RGB and sync.')
  elif key=='glyph_scan':
   glyphs=self.glyphs();px=7;ox=70;oy=32
   text(0,12,'Actual font rows, left-to-right pixels (bit 0 first)',10,NAVY,'SansB')
   for j,ch in enumerate('AB'):
    text(ox+j*112+25,26,ch,11,TEAL,'SansB')
    for r,bits in enumerate(glyphs[ord(ch)]):
     for b in range(8):d.add(Rect(ox+j*112+b*px,h-oy-(r+1)*10,px-1,9,fillColor=NAVY if bits&(1<<b) else PALE,strokeColor=None))
   for r in [0,1,2,3,7,15]:text(0,oy+r*10+8,f'row {r}',9)
   arrow(ox+59,oy+5,ox+110,oy+5,'then')
   text(308,68,'Scanline y = 0:\nA row 0, B row 0, …',9)
   text(308,111,'Next scanline y = 1:\nA row 1, B row 1, …',9)
   text(0,215,'Rows 0-15 fill a character row; then Text Memory advances to the next row of cells.',9)
  elif key=='vga_timing':
   text(0,14,'Horizontal line: 800 pixel periods',11,NAVY,'SansB')
   vals=[(640,'active 640'),(16,'front 16'),(96,'sync 96'),(48,'back 48')];x=0
   for v,s in vals:
    bw=w*v/800;d.add(Rect(x,h-51,bw,22,fillColor=TEAL if v==640 else PALE,strokeColor=white));x+=bw
   text(0,68,'Active 640  |  front porch 16  |  sync 96  |  back porch 48',9)
   text(0,104,'Vertical frame: 525 lines = 480 + 10 + 2 + 33',11,NAVY,'SansB')
   text(0,131,'25 MHz pixel clock → 40 ns / pixel → 32 µs / line → 16.8 ms / frame',10)
   text(0,157,'Frame refresh = 25,000,000 / (800 × 525) = 59.524 Hz',11,TEAL,'SansB')
   text(0,179,'Application updates are independent writes; they are not this hardware refresh clock.',9)
  elif key=='toolchain':
   flow([('C / assembly','Preprocess, compile\nAssemble object files'),('GNU linker','Script assigns sections\nELF + symbols / map'),('Image builder','IMEM / DMEM / font\nManifest + hashes')],8,68)
   flow([('Image present','Initial data in DMEM\nInstructions in IMEM'),('Startup crt0','Set stack; clear BSS\nInstall trap entry'),('main()','Application and runtime\nReturn policy / halt loop')],127,68)
   arrow(w-20,76,w-20,100);line(25,100,w-20,100);arrow(25,100,25,127)
  elif key=='printf':
   flow([('frog_printf','Format + arguments\nCalls vprintf'),('Formatter','Produces characters\nOutput callback'),('Console','Cursor / newline / scroll\nWrites character cells')],5,65)
   flow([('Text Memory','Codes at cell addresses\nExample: A = 0x41'),('Font Memory','Glyph bytes at code×16\nPixels selected by row'),('VGA hardware','Continuous raster scan\nGlobal foreground / bg')],125,65)
   arrow(w-20,70,w-20,95);line(25,95,w-20,95);arrow(25,95,25,125)
  elif key=='scanf':
   flow([('frog_scanf','Format + destinations\nCalls vscanf'),('Input / readline','Poll getc; edit / echo\nWait for completed line'),('Parser','Convert field text\nAssign bounded values')],5,65)
   box(0,111,219,66,'Arriving input','UART FIFO or PS/2 FIFO\nSet-2 decode → character events')
   arrow(220,137,237,137);arrow(237,137,237,70)
   box(265,111,w-265,80,'Illustrative %15s destination','{ pointer, capacity = 16 }\nAdi + NUL fits; up to 15 chars\nSuccessful assignment returns 1')
   text(0,209,'Decoding produces characters; parsing interprets a line according to the format.',9,TEAL)
  elif key=='execution':
   box(0,0,217,62,'C Snake rules','C source → RISC-V instructions');box(250,0,w-250,62,'BASIC Snake rules','Editable program text in DMEM')
   box(250,89,w-250,52,'Compiled BASIC interpreter','RISC-V instructions read the text')
   arrow(355,62,355,89);arrow(109,62,109,159);arrow(355,141,355,159)
   box(0,159,w,40,'The same CPU and game services','Both paths execute RISC-V and update the same public arena contract.')
  elif key=='applications':
   rows=self.svg_rows('frog-basic-session.svg',63.850);snake=self.snake_frame('snake-basic')
   d.add(Rect(0,h-192,220,165,fillColor=HexColor('#000000'),strokeColor=None))
   for j,r in enumerate([0,1,3,4,5,6,27,28]):text(5,43+j*18,rows.get(r,''),9,HexColor('#55ff55'),'Mono')
   d.add(Image(245,h-192,220,165,str(snake)))
   text(0,12,'BASIC: edited program output, 63.850 s',8.5,TEAL,'SansB');text(245,12,'BASIC Snake: score 1, paused',8.5,TEAL,'SansB')
   text(0,218,'Original replay caption: “Edited program output: EDITED ON FROG, 1, 2, 3”',9)
   text(0,240,'Blank BASIC rows omitted for legibility; no recorded success or failure text is removed.',9)
  elif key=='clocks':
   box(0,8,132,62,'Board reference','50 MHz / P11');box(193,0,w-193,62,'Portable divide-by-two wrapper','25 MHz CPU / platform / pixel clock')
   box(193,88,w-193,55,'ADC PLL','10 MHz conversion; 25 MHz interface')
   arrow(132,29,193,29);line(160,29,160,115);arrow(160,115,193,115)
   text(0,174,'KEY0: asynchronous reset assertion; synchronized release in each destination domain.',9)
   text(0,194,'Source frequencies and reset logic; no measured jitter or board clock trace is claimed.',9,GRAY)
  elif key=='deployment':
   for y,a,b,c in [(0,'RTL + constraints','Quartus compile','Fitted SOF → JTAG config'),(69,'ELF / memory manifest','UART load-image','Live IMEM / DMEM update'),(138,'Fitted base + new MIF','MIF reload + assembly','Updated SOF → JTAG config')]:flow([(a,''),(b,''),(c,'')],y,52)
   text(0,205,'Only programming / live loading changes hardware state. A plan is not execution.',9,TEAL)
  elif key=='scoreboard':
   box(0,0,205,64,'DUT pipeline','Executes instructions\nReports architectural retirement')
   box(265,0,w-265,64,'Independent predictor','Own PC, registers, memory and decode\nPredicts instruction-level effects')
   box(95,115,w-190,60,'Retirement scoreboard','Compare PC, instruction, register write,\nmemory effects and trap behavior')
   arrow(102,64,159,115);arrow(367,64,312,115)
   text(0,202,'Volatile device reads / counters need explicit handling and separate peripheral oracles.',9)
  elif key=='integration':
   box(0,0,w,68,'Earlier greeting closure: issue #208','Minimal image: 24,368 reference checks; explicit image: 30,880.\nHistorical VGA/signature acceptance and human board observation.',fill=PALE)
   box(0,91,w,78,'Later record: 7 September joystick validation','hello-name: FAIL, 54 VGA-oracle failures; 24,368 reference checks.\nc-smoke: FAIL, 2 VGA-oracle failures.\nFailures reproduced on untouched baseline 3c5247f.',fill=HexColor('#fcf2e5'))
  elif key=='diagnostic':
   flow([('Raw clock edge?','Sticky status bit 11\nIndependent of enable'),('Valid frame?','Start / parity / stop\nReceiver checks'),('Event queued?','FIFO nonempty bit 0\nSoftware consumption')],15,69)
   text(0,118,'No activity: investigate power, wiring, pin mapping and keyboard compatibility.',9)
   text(0,143,'Activity without bytes: investigate frame/data integrity, enable and FIFO state.',9)
   text(0,174,'Retained outcome: user-reported functional success; no raw status transcript.',10,TEAL,'SansB')
  elif key=='gui':
   pic('frog-gui-disconnected.png',0,0,225,128)
   pic('frog-gui-disconnected.png',244,0,225,45,(1030,12,1366,76))
   pic('frog-gui-disconnected.png',244,57,225,76,(255,395,620,515))
   text(0,151,'Enlarged connection controls (same capture)',9,TEAL,'SansB')
   pic('frog-gui-disconnected.png',0,159,w,92,(10,88,665,222))
  elif key=='cli_launcher':
   rows=self.svg_rows('frog-cli-validation.svg',1.5)
   text(0,12,'Historical CLI excerpt: 5 September 2026, source 4d82662',9,TEAL,'SansB')
   for j,r in enumerate([4,6,7,9,17]):text(0,32+j*13,rows[r],9,NAVY,'Mono')
   text(0,111,'Actual launcher source (run_gui.cmd, lines 3-8 at S)',9,TEAL,'SansB')
   lines=self.source('run_gui.cmd').decode().splitlines()[2:8]
   for i,t in enumerate(lines):text(0,129+i*13,t,9,NAVY,'Mono')
   text(0,221,'Start with run_gui.cmd. Python 3 + pyserial are prerequisites; this is not a board test.',9)
  elif key=='workflow':
   flow([('Human scope','Issue / contracts\nAcceptance criteria'),('Agent work','Isolated worktree\nBounded branch / edits'),('Validation','Checks + evidence\nFailures remain visible')],5,65)
   flow([('Review','Assess scope and claims\nIndependent if required'),('Human acceptance','Approve / exception\nPhysical observations'),('Merge / close','Evidence + handoff\nNext ordered issue')],128,65)
   arrow(w-20,70,w-20,100);line(25,100,w-20,100);arrow(25,100,25,128)
  elif key=='resources':
   vals=[('Logic elements',8115,49760),('M9K blocks',136,182),('Logical memory bits',1114112,1677312),('Allocated block bits',1253376,1677312)]
   for i,(s,a,b) in enumerate(vals):
    y=10+i*35;text(0,y+13,s,10);d.add(Rect(152,h-y-17,173,14,fillColor=PALE,strokeColor=None));d.add(Rect(152,h-y-17,173*a/b,14,fillColor=TEAL,strokeColor=None));text(337,y+13,f'{a:,} / {b:,}',9)
   text(0,165,'Registers: 3,089. Device: 10M50DAF484C7G. External I/O timing incomplete.',9)
  return d

 def glyphs(self):
  s=self.source('src/sw/assets/frog_font_cp437.c').decode();words=[int(x,16) for x in re.findall(r'^\s*(0x[0-9a-fA-F]+)u',s,re.M)]
  assert len(words)==1024
  return {ch:[(words[ch*4+r//4]>>(8*(r%4)))&255 for r in range(16)] for ch in range(256)}
 def svg_rows(self,name,seconds):
  root=ET.fromstring(self.source('wiki/presentations/assets/'+name));ns={'s':'http://www.w3.org/2000/svg'};defs={x.attrib['id']:x for x in root.findall('.//*[@id]')};rows={}
  for use in root.find("s:g[@class='motion']",ns):
   state=use.attrib.get('visibility','visible');anim=use.find('s:animate',ns)
   if anim is not None:
    for at,v in zip(map(float,anim.attrib['keyTimes'].split(';')),anim.attrib['values'].split(';')):
     if at<=seconds/float(anim.attrib['dur'].rstrip('s')):state=v
   if state=='visible':rows[int(use.attrib.get('y',0))//16]=''.join(defs[use.attrib['href'][1:]].itertext())
  return rows
 def snake_frame(self,key):
  s=self.source('wiki/presentations/assets/frog-snake-evidence.js').decode();obj=json.JSONDecoder().raw_decode(s[s.index('{'):])[0]
  im=PILImage.new('RGB',(640,480));pix=im.load()
  for y,row in enumerate(obj['screens'][key]):
   for x,ch in enumerate(row):
    for r,bits in enumerate(obj['glyphs'][str(ord(ch))]):
     for b in range(8):
      if bits&(1<<b):pix[x*8+b,y*16+r]=(85,255,85)
  p=self.out/(key+'.png');im.save(p);return p
