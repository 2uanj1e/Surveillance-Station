#!/usr/bin/env python3
"""Isolated real-x86 instruction regression, not a Linux/DSM integration test.

Uses the existing pyelftools/Unicorn environment. Executes recorder age/flag
blocks, real CheckToConvertAVC1 + ConvertAVC1 + SetAvcList, and complete
MuxSingleBlock prologue-to-return. C++ allocation/list-link service, file I/O,
UpdateHeaderInfo entry and deleting destructor are bounded hooks. The parser,
flag getters/setters, list move, write-loop and cleanup are real ELF code.

Synthetic input times are NOT observed NAS transition times. In-memory candidate
edits are explicit; --candidate-camera/--candidate-mux can validate actual files.
"""
from pathlib import Path
import argparse, hashlib, io, json, struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CB, LB, MB = 0x9000000, 0x1000000, 0x5000000
DATA, STACK, STOP, TLS = 0x20000000, 0x30000000, 0x40000000, 0x50000000
UNIT, PROCESSED, SHARED, MUX, STREAM = [DATA + n for n in (0, 0x1000, 0x2000, 0x3000, 0x5000)]
FRAME, VTABLE, DESTRUCTOR, PROCESS_STUB = [DATA + n for n in (0x10000, 0x20000, 0x21000, 0x22000)]
P64 = lambda x: struct.pack('<Q', x)
P32 = lambda x: struct.pack('<I', x & 0xffffffff)
H264, HEVC = 0x68323634, 0x68657663
NAL_SETS = {
    'h264': [bytes.fromhex('674d401e89'), bytes.fromhex('68ee3c'), bytes.fromhex('6588842122232425')],
    'hevc': [bytes.fromhex('40010c0141'), bytes.fromhex('42010160'), bytes.fromhex('2601889988776655')],
}

def load(u, blob, bias):
    elf = ELFFile(io.BytesIO(blob))
    segs = [s for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD']
    lo = min(s['p_vaddr'] for s in segs) & ~4095
    hi = (max(s['p_vaddr'] + s['p_memsz'] for s in segs) + 4095) & ~4095
    u.mem_map(bias + lo, hi - lo)
    for s in segs:
        u.mem_write(bias + s['p_vaddr'], blob[s['p_offset']:s['p_offset'] + s['p_filesz']])

class Harness:
    def __init__(self, cam, lib, base, nals, initial_flag, existing_list, distinct=False):
        self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        for blob, bias in [(cam, CB), (lib, LB), (base, MB)]: load(self.u, blob, bias)
        self.u.mem_map(DATA, 0x40000)
        self.u.mem_map(STACK, 0x10000)
        self.u.mem_map(STOP, 0x1000)
        self.u.mem_map(TLS, 0x1000)
        self.u.reg_write(UC_X86_REG_FS_BASE, TLS)
        self.u.mem_write(TLS + 0x28, P64(0x9876543212345678))
        self.nals = nals
        self.frame = b''.join(b'\x00\x00\x00\x01' + n for n in nals)
        self.u.mem_write(FRAME, self.frame or b'\0')
        self.heap = DATA + 0x30000
        self.events, self.writes, self.destructed = [], [], []
        self.headers = 0
        self.phase = ''
        self.distinct = distinct
        self.allocations, self.deletes = [], []
        self.init_unit(UNIT, initial_flag, existing_list)
        if distinct: self.init_unit(PROCESSED, initial_flag, existing_list)
        self.u.mem_write(VTABLE + 8, P64(DESTRUCTOR))
        self.u.mem_write(VTABLE + 0x18, P64(PROCESS_STUB if distinct else LB + 0x26e60))
        self.u.mem_write(STREAM, P64(VTABLE))
        self.u.mem_write(STREAM + 0x6cc8, P32(1))
        self.u.hook_add(UC_HOOK_CODE, self.hook)

    def q(self, addr): return int.from_bytes(self.u.mem_read(addr, 8), 'little')
    def d(self, addr): return int.from_bytes(self.u.mem_read(addr, 4), 'little')
    def b(self, addr): return int.from_bytes(self.u.mem_read(addr, 1), 'little')
    def reg(self, reg): return self.u.reg_read(reg)
    def put(self, addr, value): self.u.mem_write(addr, P64(value))
    def ret(self, value=0):
        sp = self.reg(UC_X86_REG_RSP)
        dest = self.q(sp)
        self.u.reg_write(UC_X86_REG_RAX, value)
        self.u.reg_write(UC_X86_REG_RSP, sp + 8)
        self.u.reg_write(UC_X86_REG_RIP, dest)
    def alloc(self, size):
        p = self.heap
        self.heap += (size + 15) & ~15
        assert self.heap < DATA + 0x40000
        self.allocations.append(p)
        return p
    def init_unit(self, unit, flag, populated):
        self.u.mem_write(unit + 0x70, bytes([flag]))
        self.put(unit + 0x20, 1234567)
        self.put(unit + 0x40, 999)
        self.put(unit + 0x58, len(self.frame))
        self.put(unit + 0x68, FRAME)
        self.put(unit + 0x98, VTABLE)
        self.u.mem_write(unit + 0xa0, P32(1))
        sent = unit + 0x78
        self.put(sent, sent); self.put(sent + 8, sent); self.put(sent + 16, 0)
        if populated:
            for n in self.nals:
                node = self.alloc(24)
                self.put(node, sent); self.put(node + 8, self.q(sent + 8))
                self.put(self.q(sent + 8), node); self.put(sent + 8, node)
                self.u.mem_write(node + 16, P32(len(n)))
            self.put(sent + 16, len(self.nals))

    def hook(self, uc, address, size, _):
        if self.phase == 'age' and address == CB + 0x4cf9fc:
            uc.emu_stop(); return
        if self.phase == 'flag' and address == CB + 0x4242b0:
            self.events.append('InputData'); uc.emu_stop(); return
        redirects = {
            CB+0x425db0: MB+0x17430, CB+0x423d40: MB+0x17440,
            LB+0x142e0: MB+0x17430, LB+0x14390: MB+0x17440,
            LB+0x154d0: MB+0x17270, LB+0x154f0: MB+0x17260,
            LB+0x154d8: MB+0x17570, LB+0x151f0: MB+0x17450,
            LB+0x15250: MB+0x17460, LB+0x14870: MB+0x174f0,
            LB+0x14840: MB+0x175a0, LB+0x152c0: LB+0x27c40,
            LB+0x145e0: LB+0x27a80,
        }
        if address in redirects:
            uc.reg_write(UC_X86_REG_RIP, redirects[address]); return
        if address == LB + 0x27a80: self.events.append('actual_ConvertAVC1')
        elif address == LB + 0x26e60: self.events.append('actual_ProcessBlock')
        elif address == LB + 0x15080: self.ret(self.alloc(self.reg(UC_X86_REG_RDI)))
        elif address == LB + 0x15190:
            # Standard list insert-before-sentinel service; parser computes node value.
            node, sent = self.reg(UC_X86_REG_RDI), self.reg(UC_X86_REG_RSI)
            self.put(node, sent); self.put(node + 8, self.q(sent + 8))
            self.put(self.q(sent + 8), node); self.put(sent + 8, node)
            self.ret()
        elif address in (LB + 0x14110, MB + 0x76d0):
            self.deletes.append(self.reg(UC_X86_REG_RDI)); self.ret()
        elif address == LB + 0x14fd0:
            ptr, n = self.reg(UC_X86_REG_RSI), self.reg(UC_X86_REG_RDX) & 0xffffffff
            assert 0 <= n <= 4096
            self.writes.append(bytes(uc.mem_read(ptr, n)))
            self.events.append('DoMuxWrite'); self.ret(1)
        elif address == LB + 0x14a10:
            self.headers += 1; self.events.append('UpdateHeaderInfo_entry'); self.ret()
        elif address == PROCESS_STUB:
            # Only distinct-object tests use a synthetic stream processor.
            self.events.append('distinct_ProcessBlock_stub'); self.ret(PROCESSED)
        elif address == DESTRUCTOR:
            unit = self.reg(UC_X86_REG_RDI) - 0x98
            assert self.d(unit + 0xa0) == 0
            assert unit not in self.destructed, 'double destructor'
            self.destructed.append(unit); self.ret()
        elif address == LB + 0x144d0:
            raise AssertionError('stack canary failure')

    def execute(self, start, args, stack_args=()):
        sp = STACK + 0x8008
        self.put(sp, STOP)
        for i, val in enumerate(stack_args): self.put(sp + 8 + i * 8, val)
        self.u.reg_write(UC_X86_REG_RSP, sp)
        for reg, val in zip((UC_X86_REG_RDI,UC_X86_REG_RSI,UC_X86_REG_RDX,UC_X86_REG_RCX,UC_X86_REG_R8,UC_X86_REG_R9), args):
            self.u.reg_write(reg, val)
        self.u.emu_start(start, STOP, count=100000)
        assert self.reg(UC_X86_REG_RIP) == STOP, f'No return at {self.reg(UC_X86_REG_RIP):x}'
        assert self.reg(UC_X86_REG_RSP) == sp + 8
        return self.reg(UC_X86_REG_RAX) & 0xffffffff

    def recorder(self, age, status):
        self.put(SHARED + 8, 1000000000)
        self.u.mem_write(SHARED + 0x2c, P32(status))
        sp = STACK + 0x8008
        self.u.reg_write(UC_X86_REG_RSP, sp)
        self.u.reg_write(UC_X86_REG_RBP, SHARED)
        self.u.reg_write(UC_X86_REG_RDX, 1000000000 + age)
        self.phase = 'age'
        self.u.emu_start(CB + 0x4cf9ec, STOP, count=500)
        override = self.b(sp + 0x23)
        self.phase = 'flag'
        self.u.reg_write(UC_X86_REG_RDI, UNIT)
        self.u.reg_write(UC_X86_REG_RBP, UNIT)
        self.u.reg_write(UC_X86_REG_RBX, MUX)
        self.put(MUX + 0xd8, DATA + 0x28000)
        self.u.emu_start(CB + 0x4cff28, STOP, count=500)
        self.phase = ''
        return override, self.b(UNIT + 0x70)

    def mux(self, codec, convert=True, skip_timestamp=False):
        self.u.mem_write(STREAM + 0x2c, P32(codec))
        result = self.execute(LB + 0x305c0, [MUX, STREAM, 0, UNIT, int(skip_timestamp), int(convert)], [1, 100])
        expected_destruct = {UNIT, PROCESSED} if self.distinct else {UNIT}
        assert set(self.destructed) == expected_destruct
        assert self.d(UNIT + 0xa0) == 0
        if self.distinct: assert self.d(PROCESSED + 0xa0) == 0
        assert self.q(UNIT + 0x40) == 999, 'original media length must be restored'
        return {
            'return_code': result, 'header_update_entries': self.headers,
            'write_calls': len(self.writes), 'written_bytes': sum(map(len,self.writes)),
            'output_hex': b''.join(self.writes).hex(), 'nal_list_count': self.q(UNIT + 0x88),
            'AVC1': self.b(UNIT + 0x70), 'destructor_calls': len(self.destructed),
            'references_balanced': True, 'original_length_restored': True,
            'timestamp_updated': self.q(MUX + 0x210) == 1234567, 'events': self.events,
        }

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo-root', type=Path, help='local repo/copy containing official and patch; autodetected from script parents')
    p.add_argument('--baseline-camera', type=Path)
    p.add_argument('--candidate-camera', type=Path)
    p.add_argument('--baseline-mux', type=Path)
    p.add_argument('--candidate-mux', type=Path)
    p.add_argument('--module-base', type=Path)
    p.add_argument('--output', type=Path, default=HERE/'candidate-regression.json')
    p.add_argument('--cleanup-target', type=lambda s: int(s,0), default=0x306f3)
    a = p.parse_args()
    repo = a.repo_root
    suffix = Path('9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139')
    if repo is None:
        repo = next((d for d in HERE.parents if (d/'patch'/suffix/'sbin/sscamerad').is_file()), None)
    if repo:
        a.candidate_camera = a.candidate_camera or repo/'patch'/suffix/'sbin/sscamerad'
        a.candidate_mux = a.candidate_mux or repo/'patch'/suffix/'lib/libsslive555.so'
        a.baseline_mux = a.baseline_mux or repo/'official'/suffix/'lib/libsslive555.so'
        a.module_base = a.module_base or repo/'official'/suffix/'lib/libssmodule_base.so'
    else:
        a.baseline_camera = a.baseline_camera or HERE/'baseline-sscamerad'
        a.baseline_mux = a.baseline_mux or ROOT/'official-payload/lib/libsslive555.so'
        a.module_base = a.module_base or ROOT/'official-payload/lib/libssmodule_base.so'
    if a.baseline_camera:
        cam = a.baseline_camera.read_bytes()
        camera_source = str(a.baseline_camera.resolve())
    else:
        # Recover exact e198018 baseline from the actual candidate (not a stand-in).
        cam = a.candidate_camera.read_bytes()
        cam = cam[:0xcff2d] + bytes.fromhex('0a442423') + cam[0xcff31:]
        camera_source = 'e198018 reconstructed from actual candidate by restoring 4 original bytes; SHA256 pinned'
    assert hashlib.sha256(cam).hexdigest() == '055e2796f1958b6729ed61c29a547dfd599d35e508b7e6c2c86bd0cee740e7bf'
    lib = a.baseline_mux.read_bytes()
    base = a.module_base.read_bytes()
    assert hashlib.sha256(lib).hexdigest() == 'b1ffc9c169f58def1d293241e8d5ba84773f0cd74f9fb78de437a14608e0143a'
    assert hashlib.sha256(base).hexdigest() == '2b08f8ef82d6d36ec458bbbeffa9ca37c8ae771da01956dd655d2b50cf935129'
    assert cam[0xcff2d:0xcff31] == bytes.fromhex('0a442423')
    assert lib[0x30810:0x30816] == bytes.fromhex('0f84cdfeffff')
    newcam = cam[:0xcff2d] + b'\x90'*4 + cam[0xcff31:]
    newlib = lib[:0x30810] + b'\x0f\x84' + struct.pack('<i', a.cleanup_target-0x30816) + lib[0x30816:]
    if a.candidate_camera:
        assert a.candidate_camera.read_bytes() == newcam, 'candidate camera differs from exact expected change'
        newcam = a.candidate_camera.read_bytes()
    if a.candidate_mux:
        assert a.candidate_mux.read_bytes() == newlib, 'candidate mux differs from exact expected change'
        newlib = a.candidate_mux.read_bytes()
    versions = [('baseline_e198018',cam,lib), ('candidate',newcam,newlib)]
    rows = []
    for label, c, l in versions:
        for codecname, codec in [('h264',H264), ('hevc',HEVC)]:
            for age in (86400,93600,93601,259200):
                for status in (0,1):
                    for initial in (0,1):
                        nals = NAL_SETS[codecname]
                        h=Harness(c,l,base,nals,initial,bool(initial))
                        override, flag=h.recorder(age,status)
                        r=h.mux(codec)
                        expected=b''.join(struct.pack('>I',len(n))+n for n in nals)
                        is_bad=label=='baseline_e198018' and initial==0 and override==1
                        assert r['header_update_entries']==1
                        assert r['written_bytes']==(0 if is_bad else len(expected))
                        assert r['output_hex']==('' if is_bad else expected.hex())
                        assert r['return_code']==0
                        rows.append(dict(version=label,codec=codecname,age_seconds=age,shared_status=status,
                                         initial_flag=initial,initial_list='valid' if initial else 'empty',
                                         computed_override=override,after_recorder_flag=flag,**r))
    guards=[]
    for label,c,l in versions:
        for distinct in (False,True):
            for skip_time in (False,True):
                for populated in (False,True):
                    h=Harness(c,l,base,NAL_SETS['h264'],1,populated,distinct=distinct)
                    r=h.mux(H264,convert=True,skip_timestamp=skip_time)
                    assert r['header_update_entries']==(0 if label=='candidate' and not populated else 1)
                    assert r['written_bytes']==(len(h.frame) if populated else 0)
                    assert r['return_code']==0
                    assert r['timestamp_updated']==(not skip_time)
                    guards.append(dict(version=label,processed_object='distinct' if distinct else 'same',
                                       skip_timestamp_update=skip_time,list_state='valid' if populated else 'empty',**r))
    raw=[]
    for label,c,l in versions:
        h=Harness(c,l,base,[b'opaque audio payload'],0,False)
        r=h.mux(0x6d706761)
        assert r['written_bytes']==len(h.frame) and r['output_hex']==h.frame.hex()
        assert r['header_update_entries']==1 and r['return_code']==0
        raw.append(dict(version=label,codec='non-H264/non-HEVC unchanged raw path',**r))
    too_short=[]
    for label,c,l in versions:
        for codecname,codec in [('h264',H264),('hevc',HEVC)]:
            for nals in ([],[b'']):
                h=Harness(c,l,base,nals,0,False)
                r=h.mux(codec)
                assert 'actual_ConvertAVC1' in r['events']
                assert r['written_bytes']==0 and r['nal_list_count']==0 and r['AVC1']==1
                assert r['header_update_entries']==(0 if label=='candidate' else 1)
                assert r['return_code']==0
                too_short.append(dict(version=label,codec=codecname,input_bytes=len(h.frame),**r))
    report={
        'scope':'isolated real machine instructions; no NAS/runtime deployment or real MP4 file I/O',
        'hooks':['C++ operator new/delete and list insert service','DoMuxWrite captures requested bytes; assumed success',
                 'UpdateHeaderInfo counted on entry; body not emulated','deleting destructor counted; object memory remains mapped',
                 'distinct-object ProcessBlock only; same-object case executes actual official ProcessBlock'],
        'actual_code':['recorder age/override/SetAVC1','CheckToConvertAVC1 and ConvertAVC1 NAL parser',
                       'MediaBlock getters/setters/SetAvcList','MuxSingleBlock complete prologue, loop, cleanup, canary and return'],
        'candidate_edits':{'sscamerad':'0xCFF2D 0A442423 -> 90909090',
                           'libsslive555.so':f'0x30810 conditional branch -> 0x{a.cleanup_target:x}'},
        'inputs':{camera_source:hashlib.sha256(cam).hexdigest(),str(a.baseline_mux):hashlib.sha256(lib).hexdigest(),
                  'candidate_camera_sha256':hashlib.sha256(newcam).hexdigest(),'candidate_mux_sha256':hashlib.sha256(newlib).hexdigest(),
                  'libssmodule_base_sha256':hashlib.sha256(base).hexdigest()},
        'instruction_chain_matrix':rows,'empty_guard_cleanup_matrix':guards,'raw_path_controls':raw,
        'zero_payload_conversion_guards':too_short,
        'assertions':'PASS','exit_status':0,
    }
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(f"PASS instruction_chain={len(rows)} guard_cleanup={len(guards)} raw_controls={len(raw)} zero_payload={len(too_short)} total={len(rows)+len(guards)+len(raw)+len(too_short)}")
    print(f'Candidate camera SHA256 {hashlib.sha256(newcam).hexdigest()}')
    print(f'Candidate mux SHA256 {hashlib.sha256(newlib).hexdigest()}')
    print(f'Report: {a.output.resolve()}')

if __name__=='__main__':main()
