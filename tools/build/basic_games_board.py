"""Install and exercise BASIC games via keyboard; never reload firmware."""
import argparse
import hashlib
import json
import re
import struct
import time

from basic_experiment_board import Board, ROOT, require, read_symbols
from tools.build.memory_map import load_repo_model
from tools.uart_ctrl.protocol import Opcode
from tools.uart_ctrl.uart_ctrl import set2_character_events

LAYOUT_IMAGE_SHA256 = '85c66eca728db6b109cf8eeb4bd9b1389268e041e9323881d9afa46ea82f9a07'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['install', 'test'])
    parser.add_argument('--port', required=True)
    parser.add_argument('--replace', choices=['CHASE'], help='Back up and remove CHASE to free a slot')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    games = {}
    for name in ['SNAKE', 'PONG', 'BREAKOUT']:
        source = (ROOT / 'src/sw/assets/basic-games' / (name.lower()+'.bas')).read_text(encoding='ascii')
        lines = source.splitlines()
        require(len(source) <= 4095 and len(lines) <= 256 and all(len(s) <= 75 for s in lines))
        games[name] = source
    if args.dry_run:
        print(json.dumps({'action': args.action, 'firmware_reload': False, 'replace': args.replace,
                          'games': {n: {'bytes': len(s), 'lines': len(s.splitlines())} for n,s in games.items()}}, indent=2))
        return
    out = ROOT / 'workdir/basic/games' / time.strftime('%Y%m%d-%H%M%S')
    out.mkdir(parents=True, exist_ok=False)
    folder = ROOT / 'workdir/build/software_images/basic-computer'
    symbols = read_symbols(folder/'basic-computer.symbols')
    require(all(n in symbols for n in ('computer', 'computer_metrics')), 'Missing computer symbols')
    model = load_repo_model(ROOT)
    board = Board(args.port)
    report = {'games': {}, 'screens': [], 'commands': 0}
    with board.transport:
        def read(address, count):
            return b''.join(struct.pack('<I', w) for w in board.read(address, count))

        expected = (folder/'basic-computer.imem.bin').read_bytes()
        require(hashlib.sha256(expected).hexdigest() == LAYOUT_IMAGE_SHA256, 'Revalidate private RV32 layout for this rebuilt image')
        require(read(model.region('imem').base, len(expected)//4) == expected, 'Firmware differs; aborting')
        report['firmware_sha256'] = hashlib.sha256(expected).hexdigest()

        def metrics():
            result = board.read(symbols['computer_metrics'], 16)
            require(result[0] == 0x42434f4d)
            return result

        def screen(label, *expected_text):
            raw = read(model.region('vga_text').base, 600)
            (out/(label+'.bin')).write_bytes(raw)
            text = '\n'.join(raw[r*80:(r+1)*80].decode('cp437') for r in range(30))
            (out/(label+'.txt')).write_text(text, encoding='utf-8')
            for wanted in expected_text:
                require(wanted.encode() in raw, f'{label}: missing {wanted}\n{text}')
            report['screens'].append(label)
            return raw

        def command(line):
            require(metrics()[1] == 0, 'Program owns keyboard; cannot submit a shell command')
            before = metrics()[2]
            for ch in line:
                for event in set2_character_events(ch):
                    board.request(Opcode.APPLICATION_INPUT,
                                  data=sum(v << (i*8) for i,v in enumerate(event)),
                                  byte_enable=(1 << len(event))-1)
            board.key('enter')
            deadline = time.monotonic()+3
            while metrics()[2] == before:
                require(time.monotonic() < deadline, 'Shell command timed out')
            report['commands'] += 1

        def stop():
            board.key('escape')
            time.sleep(.08)
            require(metrics()[1] == 0)

        def snapshot():
            # Offsets apply only to this exact, hash-verified RV32 firmware image.
            data = read(symbols['computer'], 26756//4)
            fields = struct.unpack_from('<21I', data, 20636)
            files = []
            for i in range(4):
                name = data[i*16:(i+1)*16].split(b'\0')[0].decode('ascii')
                source = data[64+i*4096:64+(i+1)*4096].split(b'\0')[0].decode('ascii')
                require(len(source) == fields[i])
                files.append({'name': name, 'source': source, 'bytes': len(source)})
            return data, files, fields

        if args.action == 'install':
            require(metrics()[1] == 0 and metrics()[9] == 0, 'Stop and save existing edits before installing')
            data, files, fields = snapshot()
            names = {f['name'] for f in files if f['name']}
            remaining = names - ({args.replace} if args.replace else set())
            require(len(remaining | set(games)) <= 4, 'Not enough slots; explicitly choose --replace CHASE')
            require(not (names & set(games)), 'Games already exist; refusing to overwrite')
            (out/'before.bin').write_bytes(data)
            (out/'backup.json').write_text(json.dumps(files, indent=2), encoding='utf-8')
            if args.replace and args.replace in names:
                command('DELETE '+args.replace)
                # DELETE marks an open matching editor dirty; its exact copy is backed up above.
                command('NEW! SNAKE')
            else:
                command('NEW SNAKE')
            for index, (name, source) in enumerate(games.items()):
                if index:
                    command('NEW '+name)
                for line in source.splitlines():
                    command(line)
                require(metrics()[8] == len(source), f'{name}: incomplete keyboard entry')
                command('SAVE')
                require(metrics()[9] == 0)
                screen(name.lower()+'-saved', name, 'FILE SAVED TO RAM')
                print(f'SAVED {name}: {len(source)} bytes', flush=True)
            _, files, _ = snapshot()
            for name, source in games.items():
                require(next(f['source'] for f in files if f['name'] == name) == source)
            report['saved_files'] = [{k:v for k,v in f.items() if k != 'source'} for f in files]
        else:
            require(metrics()[9] == 0, 'Save edits before testing games')
            stop()
            for name in games:
                command('OPEN '+name)
                command('RUN')
                time.sleep(.3)
                ready = screen(name.lower()+'-ready', name, 'SPACE')
                board.key('space')
                if name == 'PONG':
                    # First serve travels down/right. Aim at its landing cell,
                    # rather than chasing its current x once per UART frame.
                    ball = ready.index(254)
                    paddle = [x for x in range(19,57) if ready[23*80+x] == 219]
                    require(len(paddle) == 7, 'Missing Pong paddle')
                    landing = ball % 80 + (23 - ball // 80)
                    if landing > 56: landing = 112 - landing
                    delta = landing - (paddle[0]+3)
                    for _ in range((abs(delta)+1)//2):
                        board.key('d' if delta > 0 else 'a')
                if name == 'SNAKE':
                    time.sleep(1.5)
                    raw = screen('snake-growth', 'SCORE 1')
                    require(raw[17*80+40] == 4, 'Next food missing')
                    board.key('s')
                    time.sleep(.3)
                    raw = screen('snake-turn', 'SCORE 1')
                    require(any(raw[r*80+x] == 219 for r in range(15,18) for x in range(19,57)), 'Snake did not turn down')
                elif name == 'PONG':
                    deadline = time.monotonic()+15
                    scored = False
                    while time.monotonic() < deadline:
                        raw = screen('pong-live-'+str(len(report['screens'])))
                        if b'SCORE 1 ' in raw[:160]:
                            scored = True
                            break
                        time.sleep(.1)
                    require(scored, 'Pong paddle did not score during live screen-driven play')
                    screen('pong-score', 'SCORE 1')
                else:
                    time.sleep(2)
                    raw = screen('breakout-hit', 'SCORE')
                    score = int(re.search(rb'SCORE (\d+)', raw[:160])[1])
                    require(1 <= score <= 27)
                    require(sum(v == 178 for v in raw) == 81-3*score, 'Brick count disagrees with score')
                    board.key('d')
                    time.sleep(.25)
                    screen('breakout-move')
                require(metrics()[6] == 0, f'{name}: interpreter error')
                report['games'][name] = {'bytes': len(games[name]), 'lines': len(games[name].splitlines()),
                                         'error': metrics()[6]}
                stop()
            _, files, _ = snapshot()
            report['saved_files'] = [{k:v for k,v in f.items() if k != 'source'} for f in files]
        command('OPEN SNAKE')
        if args.action == 'test':
            command('RUN')
            time.sleep(.3)
        screen('final', 'SNAKE')
        report['metrics'] = metrics()
        require(report['metrics'][4] == 0, 'Keyboard queue drops')
    report['status'] = 'PASS'
    (out/'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    print('Evidence:', out)


if __name__ == '__main__':
    main()
