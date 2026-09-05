"""Operate the BASIC computer. Default acceptance replaces program RAM and all RAM files."""
import argparse
import json
import subprocess
import sys
import time
from basic_experiment_board import Board, ROOT, require, read_symbols
from tools.build.memory_map import load_repo_model
from tools.uart_ctrl.protocol import Opcode
from tools.uart_ctrl.uart_ctrl import set2_character_events

GAME = [
    '10 PRINT "CHASE THE DOT"', '20 LET X = 20', '30 LET T = 25', '40 LET S = 0',
    '50 DRAW T,10,4', '60 DRAW X,10,219', '70 LET K = KEY()', '80 IF K = 0 THEN 180',
    '90 DRAW X,10,32', '100 IF K = 97 THEN 140', '110 IF K = 100 THEN 160',
    '120 GOTO 170', '140 LET X = X - 1', '150 GOTO 170', '160 LET X = X + 1',
    '170 IF X = T THEN 210', '175 IF X < 1 THEN 300', '176 IF X > 78 THEN 320',
    '180 DRAW X,10,219', '190 WAIT 40', '200 GOTO 70', '210 LET S = S + 1',
    '220 STATUS S,1', '230 LET T = T + 5', '240 IF T < 70 THEN 50',
    '250 LET T = 5', '260 GOTO 50', '300 LET X = 1', '310 GOTO 180',
    '320 LET X = 78', '330 GOTO 180',
]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',required=True)
    p.add_argument('--dry-run',action='store_true')
    live=p.add_mutually_exclusive_group()
    live.add_argument('--screen-only',action='store_true',help='Read the live screen without loading or resetting')
    live.add_argument('--command',help='Type one line plus Enter into the already-running computer; no reload')
    live.add_argument('--key',help='Tap a named key in the already-running computer; no reload')
    args=p.parse_args()
    if args.dry_run:
        print(json.dumps({'reload':not(args.screen_only or args.command is not None or args.key),
                          'command':args.command,'key':args.key,'screen_only':args.screen_only}))
        return
    out=ROOT/'workdir/basic/computer';out.mkdir(parents=True,exist_ok=True)
    if args.screen_only or args.command is not None or args.key:
        b=Board(args.port)
        with b.transport:
            if args.key:b.key(args.key)
            if args.command is not None:
                for ch in args.command:
                    for event in set2_character_events(ch):
                        b.request(Opcode.APPLICATION_INPUT,
                                  data=sum(v<<(i*8) for i,v in enumerate(event)),
                                  byte_enable=(1<<len(event))-1)
                b.key('enter')
            time.sleep(.06)
            vga=load_repo_model(ROOT).region('vga_text').base
            raw=b''.join(v.to_bytes(4,'little') for v in b.read(vga,600))
        (out/'live.bin').write_bytes(raw)
        text='\n'.join(raw[i*80:(i+1)*80].decode('cp437') for i in range(30))
        (out/'live.txt').write_text(text,encoding='utf-8')
        if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
        print(text)
        return
    folder=ROOT/'workdir/build/software_images/basic-computer'
    symbols=read_symbols(folder/'basic-computer.symbols')
    require('computer_metrics' in symbols, 'Missing computer metrics; refusing firmware load')
    loaded=subprocess.run([sys.executable,'tools/uart_ctrl/uart_ctrl.py','--port',args.port,
                           '--transport','d2xx','--json','load-image','--image-manifest',
                           str(folder/'basic-computer.image.json')],cwd=ROOT,capture_output=True,text=True,timeout=120)
    (out/'load.json').write_text(loaded.stdout,encoding='utf-8')
    if loaded.returncode:raise RuntimeError(loaded.stdout[-3000:]+loaded.stderr)

    vga=load_repo_model(ROOT).region('vga_text').base
    transcript=[];captures=[];b=Board(args.port)
    with b.transport:
        def metrics():
            m=b.read(symbols['computer_metrics'],16)
            require(m[0]==0x42434f4d and m[4]==0, f'Computer signature/input failure: {m}')
            return m
        def type_text(text):
            for ch in text:
                for event in set2_character_events(ch):
                    b.request(Opcode.APPLICATION_INPUT,
                              data=sum(v<<(i*8) for i,v in enumerate(event)),
                              byte_enable=(1<<len(event))-1)
        def command(text):
            before=metrics()[2];type_text(text);b.key('enter')
            deadline=time.monotonic()+3
            while metrics()[2]==before:
                require(time.monotonic()<deadline, 'Command was not accepted')
            transcript.append(text)
        def screen(label,*expected):
            time.sleep(.06)
            before=time.perf_counter()
            raw=b''.join(v.to_bytes(4,'little') for v in b.read(vga,600))
            elapsed=(time.perf_counter()-before)*1000
            (out/(label+'.bin')).write_bytes(raw)
            text='\n'.join(raw[i*80:(i+1)*80].decode('cp437') for i in range(30))
            (out/(label+'.txt')).write_text(text,encoding='utf-8')
            captures.append({'label':label,'read_ms':elapsed,'metrics':metrics()})
            for wanted in expected:require(wanted.encode('ascii') in raw, f'{label}: missing {wanted}\n{text}')
            print(f'PASS {label}: '+', '.join(expected),flush=True)
            return raw
        time.sleep(.25)
        screen('01-boot','FROG BASIC COMPUTER','RAM FILES','READY')
        command('NEW HELLO')
        for line in ['30 END','10 PRINT "HELLO FROM FPGA"','20 PRINT 6 * 7']:command(line)
        screen('02-editor','10 PRINT','20 PRINT','30 END','MODIFIED')
        command('SAVE');screen('03-saved','FILE SAVED TO RAM','HELLO')
        command('NEW TEMP');command('OPEN HELLO');screen('04-open','FILE OPENED','HELLO FROM FPGA')
        command('RUN');screen('05-run','HELLO FROM FPGA','42','PROGRAM ENDED')
        command('EDIT 10');screen('06-recall','> 10 PRINT "HELLO FROM FPGA"')
        for _ in '10 PRINT "HELLO FROM FPGA"':b.key('backspace')
        command('10 PRINT "EDITED ON FROG"')
        command('OPEN HELLO');screen('07-unsaved-guard','UNSAVED EDITS')
        command('SAVE');command('NEW TEMP');command('OPEN HELLO');command('RUN')
        screen('08-edited-run','EDITED ON FROG','42','PROGRAM ENDED')
        command('999');require(metrics()[9]==0, 'Absent deletion dirtied the editor')
        screen('08b-absent-line','LINE NOT FOUND')
        command('NEW SIGNED');command('10 STATUS -2147483648,-1');command('20 END');command('RUN')
        screen('08c-signed-status','-2147483648','-1')
        b.key('escape');command('NEW! CHASE')
        for line in GAME:command(line)
        command('SAVE');command('LIST');screen('09-game-source','CHASE THE DOT','190 WAIT 40')
        command('LIST 210');screen('10-game-tail','220 STATUS S,1','330 GOTO 180')
        command('NEW TEMP');command('OPEN CHASE');command('RUN')
        raw=screen('11-game-running','CHASE THE DOT','RUNNING')
        require(raw[13*80+20]==219 and raw[13*80+25]==4)
        for _ in range(5):b.key('d');time.sleep(.09)
        raw=screen('12-game-score','SCORE 1','RUNNING')
        require(raw[13*80+25]==219 and raw[13*80+30]==4)
        b.key('escape');screen('13-game-stopped','FROG BASIC COMPUTER','RAM FILES','READY')
        require(metrics()[1]==0)
        command('NEW LOOP');command('10 GOTO 10');command('SAVE');command('RUN')
        m=metrics();time.sleep(.2);later=metrics();require(later[5]>m[5] and later[11]>m[11])
        b.key('escape');screen('14-loop-escape','10 GOTO 10','READY')
        command('10 WAIT 60000');command('20 END');command('RUN')
        m=metrics();time.sleep(.2);later=metrics();require(later[1] and later[11]>m[11])
        b.key('escape');screen('15-wait-escape','10 WAIT 60000','READY')
        command('10 PRINT "BROKEN');command('RUN');screen('16-error','ERROR AT BASIC LINE 10')
        command('EDIT 10')
        for _ in '10 PRINT "BROKEN':b.key('backspace')
        command('10 PRINT "RECOVERED"');command('RUN');screen('17-error-fixed','RECOVERED','PROGRAM ENDED')
        command('SAVE');command('DELETE LOOP');command('OPEN! CHASE');command('FILES')
        screen('18-final-directory','CHASE','HELLO','RAM DIRECTORY')
        final=metrics();require(final[1]==0)
    report={'status':'PASS','loaded_images':1,'source_entry':'UART Set-2 keyboard only',
            'commands':transcript,'captures':captures,'final_metrics':final}
    (out/'acceptance.json').write_text(json.dumps(report,indent=2),encoding='ascii')
    print(json.dumps({'status':'PASS','commands':len(transcript),'screens':len(captures),'final':final}),flush=True)


if __name__=='__main__':main()
