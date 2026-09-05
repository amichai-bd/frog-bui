"""Render saved FPGA text-memory captures with the BASIC computer image font."""
import argparse
import struct
import zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]


def chunk(kind,data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)


def render(source,font):
    text=source.read_bytes()
    if len(text)!=2400 or len(font)!=4096:raise ValueError('Expected 2400 text bytes and 4096 font bytes')
    rows=bytearray()
    for y in range(480):
        rows.append(0)
        for x in range(640):
            glyph=text[(y//16)*80+x//8]
            on=(font[glyph*16+y%16]>>(x%8))&1
            rows.extend((85,255,85) if on else (0,0,0))
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',640,480,8,2,0,0,0))
    png+=chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')
    target=source.with_suffix('.png');target.write_bytes(png);print(target)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures',nargs='+',type=Path)
    args=parser.parse_args()
    font=(ROOT/'workdir/build/software_images/basic-computer/basic-computer.vga_font.bin').read_bytes()
    for capture in args.captures:render(capture,font)
