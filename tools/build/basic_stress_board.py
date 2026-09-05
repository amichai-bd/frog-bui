"""Load and stress two BASIC VMs on FPGA; replaces the current RAM session."""
import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path
from basic_experiment_board import Board, ROOT, require, read_symbols, image_fingerprint
from tools.build.memory_map import load_repo_model
from tools.uart_ctrl.protocol import Opcode


def write(board, address, values):
    for start in range(0, len(values), 16):
        chunk = values[start:start+16]
        for i,value in enumerate(chunk):
            board.request(Opcode.BURST_WRITE,address=address+(start+i)*4,
                          data=value,burst_length=len(chunk)-i)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",required=True)
    p.add_argument("--seconds",type=float,default=180)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    if not math.isfinite(args.seconds) or args.seconds<5:p.error("--seconds must be finite and at least 5")
    if args.dry_run:
        print(json.dumps({"load":"basic-stress","port":args.port,"seconds":args.seconds,
                          "traffic":"1 KiB DMEM roundtrips, VGA write/read, Set-2 keys, CSR telemetry"}))
        return
    out=ROOT/"workdir/basic";out.mkdir(parents=True,exist_ok=True)
    (out/"stress-board.json").unlink(missing_ok=True)
    folder=ROOT/"workdir/build/software_images/basic-stress"
    manifest_path=folder/"basic-stress.image.json"
    loaded_hashes=image_fingerprint(manifest_path)
    symbols=read_symbols(folder/"basic-stress.symbols")
    require(all(name in symbols for name in ("stress_metrics", "stress_buffer", "stress_command")),
            "Missing stress symbols; refusing to load firmware")
    loaded=subprocess.run([sys.executable,"tools/uart_ctrl/uart_ctrl.py","--port",args.port,
                           "--transport","d2xx","--json","load-image","--image-manifest",
                           str(folder/"basic-stress.image.json")],cwd=ROOT,capture_output=True,text=True,timeout=120)
    (out/"stress-load.json").write_text(loaded.stdout,encoding="utf-8")
    if loaded.returncode:raise RuntimeError(loaded.stdout[-3000:]+loaded.stderr)
    vga=load_repo_model(ROOT).region("vga_text").base
    samples=[];latencies=[];expected_hash=0;sent=0;sequence=0
    b=Board(args.port)
    with b.transport:
        def metrics():
            m=b.read(symbols["stress_metrics"],32)
            require(m[0]==0, f"Target errors: {m}")
            require(m[1]==1 and m[2]==1, f"CSR/trap self-test: {m}")
            require(m[12]==0, f"Input overflow: {m}")
            require(abs(m[6]-m[7])<=1, f"VM fairness: {m}")
            return m
        time.sleep(.2)
        initial=metrics();start=time.monotonic();next_log=0
        while sequence==0 or time.monotonic()-start<args.seconds:
            sequence+=1
            values=[sequence^(i<<16)^0x5a39c7e1 for i in range(256)]
            write(b,symbols["stress_buffer"],values)
            b.request(Opcode.WRITE,address=symbols["stress_command"],data=sequence)
            deadline=time.monotonic()+3
            while b.read(symbols["stress_command"]+4,1)[0]!=sequence:
                require(time.monotonic()<deadline, "CPU memory roundtrip timeout")
            require(b.read(symbols["stress_buffer"],256)==[v^0xffffffff for v in values])
            # Host owns the last four rows; CPU animates row 5 concurrently.
            char=65+sequence%26
            text_words=[char*0x01010101]*80
            write(b,vga+26*80,text_words)
            before=time.perf_counter()
            raw=b"".join(v.to_bytes(4,"little") for v in b.read(vga,600))
            latencies.append((time.perf_counter()-before)*1000)
            require(b"TWO LIVE INTERPRETERS" in raw)
            require(raw[26*80:]==bytes([char])*320, "VGA host-write readback mismatch")
            c="wasd"[sequence%4];b.key(c);sent+=1
            expected_hash=((expected_hash<<5)-expected_hash+ord(c))&0xffffffff
            m=metrics();samples.append(m)
            elapsed=time.monotonic()-start
            if elapsed>=next_log:
                print(json.dumps({"seconds":round(elapsed,1),"transactions":sequence,
                                  "VM_rounds":m[6:8],"statements":m[4:6],"input":m[11:14],
                                  "max_slice_cycles":m[8:10],"cycle_high":m[17]}),flush=True)
                next_log=elapsed+15
        end=time.monotonic()+10
        while (m:=metrics())[13]<sent:
            require(time.monotonic()<end, "BASIC input consumption timeout")
            time.sleep(.05)
        require(m[11]==sent and m[13]==sent and m[15]==expected_hash, "Input order/hash failed")
        require(m[6]>initial[6]+10 and m[7]>initial[7]+10)
        if args.seconds>=180:require(m[17]>=1, "Natural mcycle low-word rollover not observed")
        (out/"stress-final-screen.bin").write_bytes(raw)
    report={"status":"PASS","seconds":round(time.monotonic()-start,3),"transactions":sequence,
            "dmem_bytes_each_direction":sequence*1024,"vga_bytes_written":sequence*320,
            "full_screens_read":sequence,"keys_sent_and_consumed":sent,
            "screen_ms_min":min(latencies),"screen_ms_max":max(latencies),
            "initial":initial,"final":m,"samples":samples}
    require(image_fingerprint(manifest_path)==loaded_hashes, "Stress image inputs changed during acceptance")
    report["loaded_mif_sha256"]=loaded_hashes
    (out/"stress-board.json").write_text(json.dumps(report,indent=2),encoding="ascii")
    print(json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)


if __name__=="__main__":main()
